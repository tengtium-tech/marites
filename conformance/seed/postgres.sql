-- The three accounts of SEC-014 and the empty Marites database.
CREATE ROLE marites_migration LOGIN PASSWORD 'migration';
CREATE ROLE marites_service LOGIN PASSWORD 'service';
CREATE ROLE marites_maintenance LOGIN PASSWORD 'maintenance';
CREATE DATABASE marites OWNER marites_migration;
