from flask import Blueprint, request, jsonify
from config import Config
from flask import Flask, jsonify, render_template
from flask_cors import CORS  # 导入 CORS
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
CORS(app)  # 允许所有来源的跨域请求
api_bp = Blueprint('api', __name__)

def get_db_connection():
    return psycopg2.connect(**Config.DB_CONFIG, cursor_factory=RealDictCursor)

# 接口 1: 获取高校列表 (基础数据)
@api_bp.route('/universities', methods=['GET'])
def get_universities():
    conn = get_db_connection()
    cur = conn.cursor()
    sql = """
    SELECT name, 
           ST_X(ST_Centroid(ST_Transform(geom, 4326))) as lng, 
           ST_Y(ST_Centroid(ST_Transform(geom, 4326))) as lat,
           ST_AsGeoJSON(ST_Transform(geom, 4326)) as geometry
    FROM university_campuses ORDER BY name;
    """
    cur.execute(sql)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify(rows)


# 修改 接口 2: 最近公交站点查询 (使用预存中心点)
@api_bp.route('/nearest_bus', methods=['GET'])
def get_nearest_bus():
    school_name = request.args.get('name')
    conn = get_db_connection()
    cur = conn.cursor()

    # 使用 u.centroid 字段进行距离计算和排序
    sql = """
    SELECT b.stop_name,
           ST_Distance(u.centroid::geography, b.geom::geography) AS distance_meters,
           ST_X(ST_Transform(b.geom, 4326)) as stop_lng, 
           ST_Y(ST_Transform(b.geom, 4326)) as stop_lat
    FROM university_campuses u
    CROSS JOIN LATERAL (
        SELECT stop_name, geom
        FROM bus_stops
        ORDER BY u.centroid <-> geom LIMIT 1
    ) b
    WHERE u.name = %s;
    """
    cur.execute(sql, (school_name,))
    result = cur.fetchone()
    cur.close()
    conn.close()
    return jsonify(result)

@api_bp.route('/stats/university_buffer_details', methods=['GET'])
def get_university_buffer_details():
    school_name = request.args.get('name')
    conn = get_db_connection()
    cur = conn.cursor()
    # 使用 DISTINCT ON 确保站点名称唯一
    
    sql = """
    SELECT DISTINCT ON (b.stop_name) 
           b.stop_name, 
           ST_X(ST_Transform(b.geom, 4326)) as lng, 
           ST_Y(ST_Transform(b.geom, 4326)) as lat
    FROM university_campuses u
    JOIN bus_stops b ON ST_DWithin(u.geom::geography, b.geom::geography, 100)
    WHERE u.name = %s
    ORDER BY b.stop_name; 
    """
    cur.execute(sql, (school_name,))
    stops = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify(stops)

@api_bp.route('/stats/buffer_ranking', methods=['GET'])
def get_buffer_ranking():
    conn = get_db_connection()
    cur = conn.cursor()
    # 统计唯一站点的数量
    sql = """
    SELECT u.name AS university_name,
           COUNT(DISTINCT b.stop_name) AS bus_stop_count
    FROM university_campuses u
    LEFT JOIN bus_stops b ON ST_DWithin(u.geom::geography, b.geom::geography, 100)
    GROUP BY u.id, u.name
    ORDER BY bus_stop_count DESC;
    """
    cur.execute(sql)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify(rows)