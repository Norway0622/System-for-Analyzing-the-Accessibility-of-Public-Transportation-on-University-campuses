import os

class Config:
    DB_CONFIG = {
        "host": "localhost",
        "port": "5162",
        "dbname": "J",
        "user": "postgres",
        "password": "luowei5162"
    }
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'you-will-never-guess'