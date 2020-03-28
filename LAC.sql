create or replace table dashboards.raw_lac_data as (
--BACKBONE
SELECT
orders.id::text as id
, destination_locations.name as internal_ref
, orders.created_at::date as created_date
, vendors.name as vendor
, i.description
, i.sku
, receivables.quantity
, i.current_price as unit_cost
, i.current_price * receivables.quantity as line_cost
, i.current_price * receivables.quantity as line_cost_usd
, 'USD' as currency
, i.primary_category as asset_type
, 'backbone' as source
FROM backbone_public.receivables
LEFT JOIN backbone_public.items i on i.id = receivables.item_id
LEFT JOIN backbone_public.vendors on vendors.id = i.vendor_id
LEFT JOIN backbone_public.orders on orders.id = receivables.order_id and orders.type = 'TransferOrder'
LEFT JOIN backbone_public.locations destination_locations on destination_locations.id = orders.destination_id
LEFT JOIN backbone_public.locations origin_locations on origin_locations.id = orders.origin_id
LEFT JOIN backbone_public.users on users.id = orders.user_id
    AND orders.state = 'shipped'
    AND origin_locations.type = 'Locations::DistributionCenter'
UNION ALL
--RETAIL
SELECT 
t.tranid::text as id
, c.full_name as internal_ref
, t.trandate::date as created_date
, v.companyname as vendor
, i.purchasedescription as description
, i.name as sku
, tl.item_count as quantity
, tl.item_unit_price as unit_cost
, tl.amount as line_cost
, tl.amount/COALESCE(rate,1) as line_cost_usd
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
AND t.trandate between ('01/01/2019') AND ('01/01/2020')
UNION ALL
--VMI
select vmi.id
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
, asset_type
, 'vmi' as source
from dashboards.raw_lac_vmi vmi
left join flatbook.cities c on c.name = vmi.city
LEFT JOIN dashboards.currency_exchange_monthly fx ON fx.dt = date_trunc('month',vmi.order_date)
    AND fx.base = c.currency and fx.target = 'USD'
UNION ALL
--SALTO
select project as id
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
, 'Keypads' as asset_type
, 'salto' as source
from dashboards.raw_lac_salto salto
where project_status = 'Done'
UNION ALL
--REPLACEMENTS
select CONCAT(date,city,sku) as id
, city as internal_ref
, date as created_date
, vendor
, CONCAT(asset_type,', ',size) as description
, sku as sku
, replacement_quantity as quantity
, unit_cost as unit_cost
, replacement_cost as line_cost
, replacement_cost as line_cost_usd
, 'USD' as currency
,  category
, 'replacements' as source
from dashboards.raw_lac_replacements replacements
)

