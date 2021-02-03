select
	id,
	"name",
	description,
	base_price_functions,
	increase_delta_bc_factor,
	increase_dba_factor,
	--increase_bc_deviation_base,
	--increase_bc_deviation_lower_bound,
	decrease_delta_bc_factor,
	decrease_dba_factor,
	--decrease_bc_deviation_base,
	--decrease_bc_deviation_upper_bound,
	current_date as load_date
from
	public.adjustment_strategy