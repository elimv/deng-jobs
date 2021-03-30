from python.iadb.queries.registry import register_query


@register_query("create smith travel research census existing table")
def create_smith_travel_research_census_existing_table(**configurations: str) -> str:
    sql = f"""
    CREATE OR REPLACE TABLE {configurations['database']}.ia_forecasting.{configurations['table']} (
        hotel_id VARCHAR(50) NOT NULL,
        hotel_name VARCHAR(256),
        address_1 VARCHAR(1024),
        address_2 VARCHAR(1024),
        city VARCHAR(100),
        state VARCHAR(100),
        country VARCHAR(100),
        postal_code VARCHAR(32),
        market VARCHAR(100),
        tract VARCHAR(100),
        open_date DATE,
        original_affiliation VARCHAR(256),
        rooms NUMBER(38,0),
        chain_scale VARCHAR(30),
        class VARCHAR(30),
        affiliation VARCHAR(256),
        floors NUMBER(38, 0),
        has_indoor_corridors BOOLEAN,
        metropolitan_statistical_area VARCHAR(128),
        location VARCHAR(256),
        has_restaurant BOOLEAN,
        has_convention BOOLEAN,
        has_conference BOOLEAN,
        largest_meeting_space FLOAT,
        total_meeting_space FLOAT,
        is_resort BOOLEAN,
        has_skiing BOOLEAN,
        has_spa BOOLEAN,
        has_golf BOOLEAN,
        is_boutique BOOLEAN,
        is_all_suites BOOLEAN,
        has_casino BOOLEAN,
        price VARCHAR(32),
        single_low_rate FLOAT,
        single_high_rate FLOAT,
        double_low_rate FLOAT,
        double_high_rate FLOAT,
        suite_low_rate FLOAT,
        suite_high_rate FLOAT,
        operation VARCHAR(32),
        parent_company_name VARCHAR(512),
        chain_id VARCHAR(50),
        year_affiliated DATE,
        ex_affiliation_1 VARCHAR(256),
        ex_affiliation_2 VARCHAR(256),
        ex_affiliation_3 VARCHAR(256),
        management_company_name VARCHAR(512),
        owner_company_name VARCHAR(512),
        latitude NUMBER(9,6),
        longitude NUMBER(9,6),
        status VARCHAR(32),
        report_date DATE,
        createdon TIMESTAMP
        );
    """
    return sql


@register_query("create smith travel research census existing view")
def create_smith_travel_research_census_existing_latest_view(**configurations: str) -> str:
    sql = f"""CREATE OR REPLACE VIEW
        {configurations["database"]}.ia_forecasting.smith_travel_research_census_existing_latest
    COMMENT ='SMITH TRAVEL RESEARCH CENSUS EXISTING TABLE LATEST VIEW'
    AS
    WITH latest_dates AS (
      SELECT hotel_id
          , FIRST_VALUE(report_date)
                OVER (
                    PARTITION BY hotel_id
                    ORDER BY report_date DESC, createdon DESC
                ) AS report_date
          , FIRST_VALUE(createdon)
                OVER (
                    PARTITION BY hotel_id
                    ORDER BY report_date DESC, createdon DESC
                ) AS creation_date
      FROM "DWH_STAGE"."IA_FORECASTING"."SMITH_TRAVEL_RESEARCH_CENSUS_EXISTING"
    )
    SELECT existing.hotel_id
    , existing.hotel_name
    , existing.address_1
    , existing.address_2
    , existing.city
    , existing.state
    , existing.country
    , existing.postal_code
    , existing.market
    , existing.tract
    , existing.open_date
    , existing.original_affiliation
    , existing.rooms
    , existing.chain_scale
    , existing.class
    , existing.affiliation
    , existing.floors
    , existing.has_indoor_corridors
    , existing.metropolitan_statistical_area
    , existing.location
    , existing.has_restaurant
    , existing.has_convention
    , existing.has_conference
    , existing.largest_meeting_space
    , existing.total_meeting_space
    , existing.is_resort
    , existing.has_skiing
    , existing.has_spa
    , existing.has_golf
    , existing.is_boutique
    , existing.is_all_suites
    , existing.has_casino
    , existing.price
    , existing.single_low_rate
    , existing.single_high_rate
    , existing.double_low_rate
    , existing.double_high_rate
    , existing.suite_low_rate
    , existing.suite_high_rate
    , existing.operation
    , existing.parent_company_name
    , existing.chain_id
    , existing.year_affiliated
    , existing.ex_affiliation_1
    , existing.ex_affiliation_2
    , existing.ex_affiliation_3
    , existing.management_company_name
    , existing.owner_company_name
    , existing.latitude
    , existing.longitude
    , existing.status
    , existing.report_date
    FROM SMITH_TRAVEL_RESEARCH_CENSUS_EXISTING AS existing
    LEFT JOIN latest_dates as latest
        ON existing.hotel_id = latest.hotel_id
            AND existing.report_date = latest.report_date
            AND existing.createdon = latest.creation_date;
    """
    return sql


@register_query("create smith travel research census pipeline table")
def create_smith_travel_research_census_pipeline_table(**configurations: str) -> str:
    sql = f"""
    CREATE OR REPLACE TABLE {configurations['database']}.ia_forecasting.{configurations['table']} (
        project_id VARCHAR(50) NOT NULL,
        project_name VARCHAR(256),
        address VARCHAR(1024),
        city VARCHAR(100),
        state VARCHAR(100),
        country VARCHAR(100),
        postal_code VARCHAR(32),
        market VARCHAR(100),
        tract VARCHAR(100),
        rooms NUMBER(38,0),
        projected_opening_date DATE,
        project_phase VARCHAR(64),
        affiliation VARCHAR(256),
        chain_scale VARCHAR(30),
        project_overview VARCHAR(4096),
        date_entered_pre_planning DATE,
        date_entered_planning DATE,
        date_entered_final_planning DATE,
        date_entered_construction DATE,
        date_entered_deferred DATE,
        date_entered_abandoned DATE,
        management_company_name VARCHAR(512),
        owner_company_name VARCHAR(512),
        developer_company_name VARCHAR(512),
        architect_company_name VARCHAR(512),
        parent_company_name VARCHAR(512),
        is_condotel BOOLEAN,
        has_pool BOOLEAN,
        has_restaurant BOOLEAN,
        has_business_center BOOLEAN,
        has_meeting_space BOOLEAN,
        number_of_meeting_rooms NUMBER(38, 0),
        largest_meeting_room_sq_ft FLOAT,
        total_meeting_space_sq_ft FLOAT,
        project_area_in_1000sq_ft FLOAT,
        project_value_in_million_dollars FLOAT,
        metropolitan_statistical_area VARCHAR(128),
        data_source VARCHAR(64),
        date_created DATE,
        latitude NUMBER(9,6),
        longitude NUMBER(9,6),
        status VARCHAR(32),
        report_date DATE,
        createdon TIMESTAMP
        );
    """
    return sql


@register_query("create smith travel research census pipeline view")
def create_smith_travel_research_census_pipeline_latest_view(**configurations: str) -> str:
    sql = f"""CREATE OR REPLACE VIEW
        {configurations["database"]}.ia_forecasting.smith_travel_research_census_pipeline_latest
    COMMENT ='SMITH TRAVEL RESEARCH CENSUS PIPELINE TABLE LATEST VIEW'
    AS
    WITH latest_dates AS (
      SELECT project_id
          , FIRST_VALUE(report_date)
                OVER (
                    PARTITION BY project_id
                    ORDER BY report_date DESC, createdon DESC
                ) AS report_date
          , FIRST_VALUE(createdon)
                OVER (
                    PARTITION BY project_id
                    ORDER BY report_date DESC, createdon DESC
                ) AS creation_date
      FROM "DWH_STAGE"."IA_FORECASTING"."SMITH_TRAVEL_RESEARCH_CENSUS_PIPELINE"
    )
    SELECT pipeline.project_id
    , pipeline.project_name
    , pipeline.address
    , pipeline.city
    , pipeline.state
    , pipeline.country
    , pipeline.postal_code
    , pipeline.market
    , pipeline.tract
    , pipeline.rooms
    , pipeline.projected_opening_date
    , pipeline.project_phase
    , pipeline.affiliation
    , pipeline.chain_scale
    , pipeline.project_overview
    , pipeline.date_entered_pre_planning
    , pipeline.date_entered_planning
    , pipeline.date_entered_final_planning
    , pipeline.date_entered_construction
    , pipeline.date_entered_deferred
    , pipeline.date_entered_abandoned
    , pipeline.management_company_name
    , pipeline.owner_company_name
    , pipeline.developer_company_name
    , pipeline.architect_company_name
    , pipeline.parent_company_name
    , pipeline.is_condotel
    , pipeline.has_pool
    , pipeline.has_restaurant
    , pipeline.has_business_center
    , pipeline.has_meeting_space
    , pipeline.number_of_meeting_rooms
    , pipeline.largest_meeting_room_sq_ft
    , pipeline.total_meeting_space_sq_ft
    , pipeline.project_area_in_1000sq_ft
    , pipeline.project_value_in_million_dollars
    , pipeline.metropolitan_statistical_area
    , pipeline.data_source
    , pipeline.date_created
    , pipeline.latitude
    , pipeline.longitude
    , pipeline.status
    , pipeline.report_date
    , pipeline.createdon
    FROM SMITH_TRAVEL_RESEARCH_CENSUS_PIPELINE AS pipeline
    LEFT JOIN latest_dates as latest
        ON pipeline.project_id = latest.project_id
            AND pipeline.report_date = latest.report_date
            AND pipeline.createdon = latest.creation_date;
    """
    return sql
