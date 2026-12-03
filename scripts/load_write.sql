-- One transaction adds ten sensor rows and one row in each prediction table.
\set first_unit random(1, 991)
BEGIN;
SELECT nextval('load_test_cycle') AS cycle \gset

INSERT INTO sensor_readings (
    equipment_id, cycle, s2, s3, s4, s7, s8, s9, s11, s12, s13, s14, s15, s17, s20, s21, rul
)
SELECT id, :cycle, 645.7, 1592.2, 1408.1, 554.7, 2388.1, 9052.3,
       47.2, 522.1, 2388.2, 8142.3, 8.4, 394, 39.0, 23.3, 37
FROM equipment
WHERE dataset = 'LOAD' AND unit_number BETWEEN :first_unit AND :first_unit + 9;

INSERT INTO physics_predictions (equipment_id, cycle, predicted_degradation)
SELECT id, :cycle, 0.86
FROM equipment
WHERE dataset = 'LOAD' AND unit_number = :first_unit;

INSERT INTO ml_predictions (equipment_id, cycle, predicted_rul, defect_probability, residual, model_version)
SELECT id, :cycle, 37, 0.25, 0.04, 'load-test'
FROM equipment
WHERE dataset = 'LOAD' AND unit_number = :first_unit;
COMMIT;
