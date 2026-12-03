\set ON_ERROR_STOP on

BEGIN;

CREATE SEQUENCE load_test_cycle START WITH 225;

INSERT INTO equipment (name, type, dataset, unit_number, install_date)
SELECT 'Load test turbofan ' || unit_number, 'turbofan', 'LOAD', unit_number, DATE '2024-01-01'
FROM generate_series(1, 1000) AS units(unit_number);

INSERT INTO sensor_readings (
    equipment_id, cycle, s2, s3, s4, s7, s8, s9, s11, s12, s13, s14, s15, s17, s20, s21, rul
)
SELECT id, cycle, 642.5 + cycle / 100.0, 1589.7, 1405.2, 554.4, 2388.1, 9050.5,
       47.1, 521.6, 2388.2, 8138.9, 8.4, 393, 39.1, 23.4, 224 - cycle
FROM equipment CROSS JOIN generate_series(1, 224) AS cycles(cycle)
WHERE dataset = 'LOAD';

INSERT INTO physics_predictions (equipment_id, cycle, predicted_degradation)
SELECT equipment_id, cycle, cycle / 224.0
FROM sensor_readings JOIN equipment ON equipment.id = sensor_readings.equipment_id
WHERE dataset = 'LOAD';

INSERT INTO ml_predictions (equipment_id, cycle, predicted_rul, defect_probability, residual, model_version)
SELECT equipment_id, cycle, least(125, rul + 40), 0.25, 0.04, 'load-test'
FROM sensor_readings JOIN equipment ON equipment.id = sensor_readings.equipment_id
WHERE dataset = 'LOAD';

INSERT INTO alerts (equipment_id, ml_prediction_id, cycle, severity, message)
SELECT equipment_id, id, cycle, 'warning', 'Synthetic warning for load testing'
FROM ml_predictions
WHERE model_version = 'load-test' AND cycle = 224;

COMMIT;
ANALYZE;
