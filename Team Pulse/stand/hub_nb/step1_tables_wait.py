from tactuality import tables_wait

awaited_tables = [
    "usr_cross_data.hr_executive_proteus",
    "usr_cross_data.office_traffic_attendance",
    "usr_cross_data.vacancy_daily",
    #"usr_cross_data.hr_digest_office",
    "usr_cross_data.mdm_employee_application_grt",
    "prod_v_sse_crossdata.performance_metric_m",
    "usr_mlpa.ai_bi_all_copilots_usage_digest_weekly",
    "prod_v_hrmart.summary_evaluation"
]
tables_wait(
    tables=awaited_tables,
    gp_service="cross"
)