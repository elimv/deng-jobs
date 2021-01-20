select
	id,
	rule_id,
	criteria,
	criteria_value,
	is_enabled,
	flex_rule_id,
	current_date as load_date
from
	public.rule_flippers
