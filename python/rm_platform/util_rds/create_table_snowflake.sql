CREATE TABLE rm_platform.rds_sync.adjustment_strategy (
	id NUMBER(38,0),
	"name" varchar,
	description varchar,
	base_price_functions variant,
	increase_delta_bc_factor variant,
	increase_dba_factor variant,
	increase_bc_deviation_base NUMBER(38,0),
	increase_bc_deviation_lower_bound NUMBER(6,5),
	decrease_delta_bc_factor variant,
	decrease_dba_factor variant,
	decrease_bc_deviation_base NUMBER(38,0),
	decrease_bc_deviation_upper_bound variant,
    load_date date
);


CREATE TABLE rm_platform.rds_sync.flex_rules (
	id NUMBER(38,0),
	"template" varchar,
	canary boolean,
	conditions variant,
	parent_flex_rule_id NUMBER(38,0),
	actions variant,
	"version" varchar,
	"label" varchar,
	load_date date
);

CREATE TABLE rm_platform.rds_sync.rule_flippers (
	id NUMBER(38,0),
	rule_id varchar,
	criteria varchar,
	criteria_value varchar,
	is_enabled boolean,
	flex_rule_id NUMBER(38,0),
	load_date date
);
