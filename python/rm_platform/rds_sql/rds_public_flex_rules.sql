select
	id,
	"template",
	canary,
	conditions,
	parent_flex_rule_id,
	actions,
	"version",
	"label",
	current_date as load_date
from
	public.flex_rules