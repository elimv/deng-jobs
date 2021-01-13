
{{
    config(
        materialized="ephemeral",
        schema = "staging"
    )
}}


with
--CTE to get minimum and maximum date of contract assignment
contract_dates AS
(
SELECT to_date(MIN(UCA.CONTRACT_START_DATE)) as CONTRACT_START_DATE
       ,to_date(MAX(UCA.CONTRACT_END_DATE)) as CONTRACT_END_DATE
FROM {{source('netsuite','unit_contract_assignment')}} UCA 
),
--CTE to get account period details
account_period AS 
(
 SELECT DISTINCT acp.accounting_period_id
 ,acp.starting 
 ,acp.ending  
 ,acp.name
 FROM {{source('netsuite','accounting_periods')}} acp 
    WHERE acp._fivetran_deleted = FALSE
    AND acp.quarter = 'No'
    AND acp.year_0 = 'No'
    AND acp.is_adjustment = 'No'
),
--CTE to get minimum and maximum date present in NetSuite accounting tables
accounting_dates AS
(
 SELECT to_date(MIN(a.starting)) as starting
 ,to_date(MAX(a.ending)) as ending
 FROM account_period a
)
--CTE to get date difference to get missing accounting periods
,reqd_months as
(
 SELECT datediff(month,CONTRACT_START_DATE,starting) as start_diff
,starting
,CONTRACT_START_DATE
,datediff(month,ending,CONTRACT_END_DATE) as end_diff
,ending
,CONTRACT_END_DATE
 FROM accounting_dates 
 CROSS JOIN contract_dates
),

--CTE to get maximum accounting period to generate accounting period for missing periods in NetSuite
max_acc_period as

( 
 SELECT max(acp.accounting_period_id) as max_id
 FROM {{source('netsuite','accounting_periods')}} acp
    WHERE acp._fivetran_deleted = FALSE
    AND acp.quarter = 'No'
    AND acp.year_0 = 'No'
    AND acp.is_adjustment = 'No'
),

--- Creating CTE for Dates. Output columns will be Date, Its Month and Year starting with date given  2010-01-01(random date)
date_dim as 
(
 SELECT dateadd(month,seq4(),'2010-01-01') as FirstDayOfMonth
 ,month(dateadd(month,seq4(),'2010-01-01')) as MTH
 ,year(dateadd(month,seq4(),'2010-01-01')) as YR
 FROM table(generator(rowcount=>1000))
 )

-- Joining Reqd Dates with fulll superset of dates fetched from date_dim CTE
SELECT max_id+row_number() over(order by FirstDayOfMonth) as accounting_period_id
,to_date(FirstDayOfMonth) as starting
,to_date(last_day(FirstDayOfMonth,'month')) as ending 
,monthname(to_date(FirstDayOfMonth))||' '||year(to_date(FirstDayOfMonth)) as name
FROM reqd_months 
CROSS JOIN max_acc_period 
JOIN date_dim  ON
(

  -- BELOW JOIN is to get dates that are required on lower end based on YEAR and MONTH
  ((YR< year(starting) or (YR= year(starting) and MTH<month(starting))) AND (YR> year(CONTRACT_START_DATE) or (YR= year(CONTRACT_START_DATE) and MTH>=month(CONTRACT_START_DATE))))
 OR
    -- And this BELOW JOIN is to get dates that are required on upper end based on YEAR and MONTH
  ((YR< year(CONTRACT_END_DATE) or (YR= year(CONTRACT_END_DATE) and MTH<=month(CONTRACT_END_DATE))) AND (YR> year(ending) or (YR= year(ending) and MTH>month(ending))))
)

UNION ALL 
--UNION all the accounting periods coming from NetSuite
SELECT * FROM account_period