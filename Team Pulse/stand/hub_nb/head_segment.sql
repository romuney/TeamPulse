DROP TABLE IF EXISTS unit_head_segmentation;
create table unit_head_segmentation as

select
    uhs.*,
    priority_segment as segment,
    priority_segment_desc as segment_name,
    segment_name_new as segment_desc,
    -- 21.12 (владелец, прод-ноутбук «TeamPulse Hub_Prod»): segment_desc — теперь из segment_name_new, прежний
    -- источник (priority_segment_desc) — под именем segment_name; segment_desc_full — почему руководитель
    -- отнесён к сегменту, metric_rationale — описание сегмента. В org_structure не передаются (текст на строку
    -- человека не нужен): их читает только «hub · 3» → teampulse_hub_unit → «to click»
    segment_desc_full,
    metric_rationale,
    --tpm.is_top_management,  is_top_functional, is_middle_it, is_middle_ops, is_middle_corporate, is_line_it, is_line_ops, is_line_corporate, --is_support_it, is_support_ops, is_support_corporate
    --total_segments, tpm.priority_segment_team_size,
    sm.block_id_array suggested_metrics
from unit_head_structure uhs
left join usr_cross_data.team_pulse_manager_segments tpm on uhs.leader_mdm_employee_rk = tpm.mdm_employee_rk
left join usr_cross_data.team_pulse_segment_metrics sm on tpm.priority_segment = sm.segment
where 1=1
