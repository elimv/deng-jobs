class Constants:
    sonder_unit_performance_s3_key = (
        "investment_analyst_database/sonder_forecasting/sonder-unit-performance.csv"
    )
    sonder_building_aggregation_s3_key = (
        "investment_analyst_database/sonder_forecasting/sonder-building-bed-sleep-aggregation.csv"
    )
    sonder_buildings_augmented_with_features_s3_key = (
        "investment_analyst_database/sonder_forecasting/"
        "sonder-building-bed-sleep-aggregation-with-additional-features.csv"
    )
    airbnb_performance_base_s3_key = "investment_analyst_database/airbnb_forecasting"
    airbnb_performance_results_manifest_file_name = "airbnb-performance-results-manifest.json"
    airbnb_monthly_performance_results_manifest_s3_key = (
        f"{airbnb_performance_base_s3_key}/{airbnb_performance_results_manifest_file_name}"
    )
    airbnb_augmented_data_manifest_file_name = "augmented-airbnb-results-manifest.json"
    airbnb_augmented_data_manifest_s3_key = (
        f"{airbnb_performance_base_s3_key}/{airbnb_augmented_data_manifest_file_name}"
    )
    airbnb_performance_augmented_with_features_s3_key = (
        f"{airbnb_performance_base_s3_key}/airbnb-performance-with-additional-features.csv"
    )

    str_hotel_performance_base_s3_key = (
        "investment_analyst_database/hotel_forecasting/smith_travel_research"
    )
    str_hotel_performance_results_s3_key = (
        f"{str_hotel_performance_base_s3_key}/smith-travel-research-hotel-performance.csv"
    )
    str_hotel_performance_augmented_with_features_s3_key = (
        f"{str_hotel_performance_base_s3_key}/"
        f"smith-travel-research-hotel-performance-with-additional-features.csv"
    )

    kalibri_hotel_performance_base_s3_key = "investment_analyst_database/hotel_forecasting/kalibri"
    kalibri_hotel_performance_results_s3_key = (
        f"{kalibri_hotel_performance_base_s3_key}/kalibri-hotel-performance.csv"
    )
    kalibri_hotel_performance_augmented_with_features_s3_key = (
        f"{kalibri_hotel_performance_base_s3_key}/"
        f"kalibri-hotel-performance-with-additional-features.csv"
    )
