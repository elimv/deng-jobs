select
  a.city,
  a.date,
  a.br_count,
  adr,
  revpar
from dashboards.pricing_corr_adr a
left join dashboards.pricing_corr_revpar r on r.city = a.city
and r.date = a.date
and r.br_count = a.br_count
where adr is not null
{% if backfill %}
and a.date between DATEADD(day,-89,'{{run_date}}') and '{{run_date}}'
{% else %}
and a.date between DATEADD(day,-89, current_date) and current_date
{% endif %}
order by 1,3,2
