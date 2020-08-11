--BACKBONE
SELECT
orders.id::text as id
, destination_locations.name as internal_ref
, orders.created_at::date as created_date
, vendors.name as vendor
, i.description
, i.sku
, receivables.quantity
, COALESCE(n.average_cost,i.current_price) as unit_cost
, unit_cost * receivables.quantity as line_cost
, unit_cost * receivables.quantity as line_cost_usd
, 'USD' as currency
, i.primary_category as category
, 'backbone' as source
FROM backbone_public.receivables
LEFT JOIN backbone_public.items i on i.id = receivables.item_id
LEFT JOIN backbone_public.vendors on vendors.id = i.vendor_id
LEFT JOIN backbone_public.orders on orders.id = receivables.order_id and orders.type = 'TransferOrder'
LEFT JOIN backbone_public.locations destination_locations on destination_locations.id = orders.destination_id
LEFT JOIN backbone_public.locations origin_locations on origin_locations.id = orders.origin_id
LEFT JOIN backbone_public.users on users.id = orders.user_id
LEFT JOIN (SELECT i.backbone_item_sku
            , avg(il.average_cost) as average_cost
            FROM (SELECT * FROM netsuite_public.items WHERE _fivetran_deleted = 'false') i
            JOIN netsuite_public.item_location_map il on il.item_id = i.item_id
            WHERE il.average_cost > 0
            GROUP BY 1) n on n.backbone_item_sku = i.sku
WHERE orders.state = 'shipped'
AND origin_locations.type = 'Locations::DistributionCenter'

UNION ALL

--RETAIL
SELECT 
t.tranid::text as id
, case when c.full_name is not null then c.full_name
    when l.name = 'New York' then 'New York City'
    when l.name = 'Washington' then 'Washington D.C.'
    else split_part(l.name,' (',1) end as internal_ref
, t.trandate::date as created_date
, v.companyname as vendor
, i.purchasedescription as description
, i.name as sku
, tl.item_count as quantity
, tl.item_unit_price as unit_cost
, tl.amount as line_cost
, tl.amount/COALESCE(fx.rate,1) as line_cost_usd
, cur.symbol AS currency
, coalesce(icat.list_item_name, icatd.item_category__deprecated_name) as category
, 'retail'
FROM netsuite_public.transactions t
JOIN netsuite_public.transaction_lines tl on t.transaction_id = tl.transaction_id
JOIN netsuite_public.currencies cur ON cur.currency_id = t.currency_id
JOIN netsuite_public.items i ON i.item_id = tl.item_id
JOIN netsuite_public.item_vendor_map ivm ON ivm.item_id = tl.item_id
LEFT JOIN netsuite_public.item_color ic ON ic.item_color_id = i.color_id
LEFT JOIN netsuite_public.item_category icat ON icat.list_id = i.item_category_id
LEFT JOIN netsuite_public.item_category__deprecated icatd on icatd.item_category__deprecated_id = i.item_category_id
JOIN netsuite_public.vendors v ON v.vendor_id = ivm.vendor_id
JOIN netsuite_public.purchase_type pt ON pt.list_id = t.purchase_type_id
LEFT JOIN netsuite_public.procurement_status pst ON pst.list_id = t.procurement_status_id
LEFT JOIN netsuite_public.procurement_stage psg ON psg.list_id = t.procurement_stage_id
LEFT JOIN netsuite_public.customers c ON tl.unit_line_id = c.customer_id
LEFT JOIN netsuite_public.locations l ON l.location_id = t.location_id
LEFT JOIN dashboards.currency_exchange_monthly fx ON fx.dt = date_trunc('month',t.trandate)
    AND fx.base = cur.symbol and fx.target = 'USD'
WHERE pt.list_item_name in ('Bulk (Sync with Backbone)', 'Retail')
AND ivm.vendor_code is not null
AND t.transaction_type in ('Purchase Order')
AND t.status not in ('Closed','Rejected by Supervisor','Pending Supervisor Approval')
AND coalesce(psg.list_item_name,pst.list_item_name) = 'Purchased'
AND tl.item_credit <> 'T'
AND t.class_for_import_id = '7'
AND l.full_name not in ('Canada : Montreal : Warehouse - MTL - DC(Backbone)','USA : Los Angeles : Warehouse - ONT - DC')
//AND t.trandate >= '01/01/2019'

UNION ALL

--VMI
select
vmi.id
, city as internal_ref
, order_date as created_date
, vendor
, vmi.description
, sku
, quantity
, unit_cost
, unit_cost * quantity as line_cost
, line_cost/COALESCE(fx.rate,1) as line_cost_usd
, c.currency
, asset_type as category
, 'vmi' as source
from (select * from dashboards.raw_lac_vmi where upload_date = (select max(upload_date) from dashboards.raw_lac_vmi)) vmi
left join flatbook.cities c on c.name = vmi.city
LEFT JOIN dashboards.currency_exchange_monthly fx ON fx.dt = date_trunc('month',vmi.order_date)
    AND fx.base = c.currency and fx.target = 'USD'

UNION ALL

--SALTO
select
project as id
, project as internal_ref
, sign_date as created_date
, 'Salto' as vendor
, NULL as description
, NULL as sku
, quantity
, line_cost / quantity as unit_cost
, line_cost
, line_cost as line_cost_usd
, 'USD' as currency
, 'Keypads' as category
, 'salto' as source
from (select * from dashboards.raw_lac_salto where upload_date = (select max(upload_date) from dashboards.raw_lac_salto)) salto
where project_status = 'Done'
  
UNION ALL

--REPLACEMENTS
select
CONCAT(date,city,sku) as id
, city as internal_ref
, date as created_date
, vendor
, CONCAT(asset_type,', ',size) as description
, sku as sku
, replacement_quantity as quantity
, -unit_cost as unit_cost
, -replacement_cost as line_cost
, -replacement_cost as line_cost_usd
, 'USD' as currency
,  category as asset_type
, 'replacements' as category
from (select * from dashboards.raw_lac_replacements where upload_date = (select max(upload_date) from dashboards.raw_lac_replacements)) replacements

UNION ALL

--EXPENSIFY
select
t.tranid::text as id
, case when c.full_name is not null then c.full_name
    when l.name = 'New York' then 'New York City'
    when l.name = 'Washington' then 'Washington D.C.'
    else split_part(l.name,' (',1) end as internal_ref
, t.trandate::date as created_date
, case when split_part(tl.memo,': ',1) in ('Mileage','OA - Transportation','OA Cost - Transportation') then NULL
    else split_part(split_part(tl.memo,': ',2),' -',1) end as vendor
, case when split_part(tl.memo,': ',1) in ('Mileage','OA - Transportation','OA Cost - Transportation') then split_part(tl.memo,': ',2)
    else split_part(split_part(tl.memo,': ',2),' -',2) end as description
, NULL as sku
, 1 as quantity
, tl.amount as unit_cost
, tl.amount as line_cost
, tl.amount/COALESCE(fx.rate,1) as line_cost_usd
, cur.symbol AS currency
, split_part(tl.memo,': ',1) as category
, 'expensify' as source
FROM netsuite_public.transactions t
JOIN netsuite_public.transaction_lines tl on t.transaction_id = tl.transaction_id
LEFT JOIN netsuite_public.customers c on c.customer_id = tl.unit_line_id
JOIN netsuite_public.locations l on t.location_id = l.location_id
JOIN netsuite_public.classes cl on tl.class_id = cl.class_id
JOIN netsuite_public.currencies cur ON cur.currency_id = t.currency_id
LEFT JOIN dashboards.currency_exchange_monthly fx ON fx.dt = date_trunc('month',t.trandate)
    AND fx.base = cur.symbol and fx.target = 'USD'
WHERE t.transaction_type = 'Expense Report'
AND cl.full_name = 'Operations : Onboarding'
AND tl.expense_category_id not in ('135','151','159','188','189','209','214','225','229','238','340','341','347')


UNION ALL

--EXPENSES
SELECT 
t.tranid::text as id
, case when c.full_name is not null then c.full_name
    when l.name = 'New York' then 'New York City'
    when l.name = 'Washington' then 'Washington D.C.'
    else split_part(l.name,' (',1) end as internal_ref
, t.trandate::date as created_date
, replace(e.full_name,split_part(e.full_name,' ',1),'') as vendor
, tl.memo as description
, NULL as sku
, 1 as quantity
, tl.amount as unit_cost
, tl.amount as line_cost
, tl.amount/COALESCE(fx.rate,1) as line_cost_usd
, cur.symbol AS currency
, a.name as category
, 'expense'
FROM netsuite_public.transactions t
JOIN netsuite_public.transaction_lines tl on t.transaction_id = tl.transaction_id
JOIN netsuite_public.currencies cur ON cur.currency_id = t.currency_id
JOIN netsuite_public.purchase_type pt ON pt.list_id = t.purchase_type_id
JOIN netsuite_public.classes cl on tl.class_id = cl.class_id
JOIN netsuite_public.accounts a on tl.account_id = a.account_id
JOIN netsuite_public.entity e on e.entity_id = t.entity_id
LEFT JOIN netsuite_public.customers c ON tl.unit_line_id = c.customer_id
LEFT JOIN netsuite_public.locations l ON l.location_id = t.location_id
LEFT JOIN dashboards.currency_exchange_monthly fx ON fx.dt = date_trunc('month',t.trandate)
    AND fx.base = cur.symbol and fx.target = 'USD'
WHERE t.transaction_type <> 'Purchase Order' 
AND pt.list_item_name <> 'Retail' 
AND pt.list_item_name <> 'Bulk (Sync with Backbone)' 
AND cl.name = 'Onboarding'
AND a.accountnumber in ('73610','73615','73618','61155','73705','73710','73715','73720','73725','73730','73735','73755','73760','73765','73770','73805','73810','73840','73855','73860','73865','73870','73875','73880','73885','73890','73900','61130')
)