\getenv app_password APP_DB_PASSWORD
CREATE ROLE app_user LOGIN PASSWORD :'app_password';
GRANT CREATE, USAGE ON SCHEMA public TO app_user;
