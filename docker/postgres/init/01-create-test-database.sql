-- Runs once, on first initialisation of the data volume.
-- Separate database for integration tests so they never touch demo data (DECISIONS D-022).
CREATE DATABASE medirelay_test;
