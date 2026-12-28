SELECT t.display_name AS technician,
       s.start_time,
       s.customer_id,
       s.status,
       s.reason
FROM final_schedule AS s
JOIN technician AS t ON s.technician_id = t.id
WHERE s.service_date = CURRENT_DATE + 1
ORDER BY t.display_name, s.start_time;
