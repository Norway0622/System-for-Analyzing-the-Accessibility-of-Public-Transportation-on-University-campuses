<template>
  <div class="layout-wrapper">
    <aside class="sidebar">
      <div class="header">
        <div class="logo-box">🚌</div>
        <h2>校区公交分析系统</h2>
      </div>

      <div class="control-group">
        <p class="label">选择目标校区</p>
        <el-select 
          v-model="selectedCampus" 
          placeholder="搜索或选择校区" 
          filterable
          @change="handleCampusChange"
          style="width: 100%"
        >
          <el-option
            v-for="item in campusList"
            :key="item.name"
            :label="item.name"
            :value="item.name"
          />
        </el-select>
      </div>
      
  <div class="control-group">
    <p class="label">功能操作</p>
    <div class="button-group" style="display: flex; flex-direction: column; gap: 10px;">
      <el-button 
        type="primary" 
        @click="fetchNearestBus" 
        :disabled="!selectedCampus"
      >
         查询最近站点
      </el-button>
      <el-button 
        type="success" 
        @click="fetchBufferStats" 
        :disabled="!selectedCampus"
      >
         100m内站点统计
      </el-button>
    </div>
  </div>

  <div v-if="nearestBus" class="stats-container animate-fade-in">
  <p class="label">最近公交站信息</p>
  <div class="data-item">
    <div class="bus-info">
      <h3>{{ nearestBus.stop_name }}</h3>
      <p><i class="el-icon-location"></i> 距离：{{ Math.round(nearestBus.distance_meters) }} 米</p>
      <p style="font-size: 0.8rem; color: #666; margin-top: 5px;">
        <i class="el-icon-position"></i> 
        坐标：{{ nearestBus.stop_lng.toFixed(5) }}, {{ nearestBus.stop_lat.toFixed(5) }}
      </p>
    </div>
  </div>
</div>
<div v-if="bufferStops.length > 0" class="stats-container animate-fade-in" style="margin-top: 7px;">
  <p class="label">100m内站点统计</p>
  <div class="summary-badge">
    共发现 <span>{{ bufferStops.length }}</span> 个站点
  </div>
  
  <div class="stop-list">
    <div v-for="(stop, index) in bufferStops" :key="index" class="data-item stop-item">
      <i class="el-icon-location-information"></i>
      <span class="stop-name">{{ stop.stop_name }}</span>
    </div>
  </div>
</div>


    </aside>

    <main class="map-container" id="map">
      </main>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css' // 必须引入 CSS，否则地图会乱

const campusList = ref([])
const selectedCampus = ref('')
const stats = ref(null)

let map = null
let geoJsonLayer = null // 用来存放校区边界的图层

// 1. 初始化地图
const initMap = () => {
  // 初始化地图中心
  map = L.map('map', {
    zoomControl: false // 可选：关闭缩放按钮让界面更干净
  }).setView([23.05, 113.38], 13);

  // 使用 CartoDB Positron 底图
  L.tileLayer(
  'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png',
  { maxZoom: 19 }
).addTo(map);

};

// 2. 获取列表
const getCampusList = async () => {
  const res = await axios.get('http://localhost:5000/api/universities')
  campusList.value = res.data
}

// 在 script setup 顶部定义一个变量来存储中心点标记
let centerMarker = null; 

const nearestBus = ref(null); // 存储最近站点数据
let busMarker = null;        // 存储地图上的公交站标记图层

// 新增：获取最近公交站
const fetchNearestBus = async () => {
  if (!selectedCampus.value) return;
  
  try {
    const res = await axios.get(`http://localhost:5000/api/nearest_bus?name=${selectedCampus.value}`);
    nearestBus.value = res.data;

    if (nearestBus.value) {
      // 1. 清理旧的公交站标记
      if (busMarker) map.removeLayer(busMarker);

      // 2. 创建新标记 (使用蓝色或绿色区分校区中心)
      const { stop_lat, stop_lng, stop_name, distance_meters } = nearestBus.value;
      
      busMarker = L.marker([stop_lat, stop_lng], {
        icon: L.divIcon({
          className: 'custom-bus-icon',
          html: `<div style="background-color: #4834d4; width: 12px; height: 12px; border-radius: 50%; border: 2px solid white; box-shadow: 0 0 5px rgba(0,0,0,0.3);"></div>`,
          iconSize: [12, 12]
        })
      }).addTo(map);

      // 3. 绑定弹窗并自动打开
      busMarker.bindPopup(`
        <div style="font-family: sans-serif">
          <strong style="color: #4834d4">🚌 ${stop_name}</strong><br>
          <small>距离中心点: ${Math.round(distance_meters)}米</small>
        </div>
      `).openPopup();

      // 4. 视角微调：同时包含校区中心和公交站
      const group = new L.featureGroup([geoJsonLayer, busMarker]);
      map.flyToBounds(group.getBounds(), { padding: [70, 70], duration: 1.5 });
    }
  } catch (err) {
    console.error("获取公交站失败:", err);
  }
};

const handleCampusChange = async (val) => {
  if (!val) return;
  
  // 重置状态
  nearestBus.value = null; 
  if (busMarker) map.removeLayer(busMarker);
  if (busStopsLayer.value) map.removeLayer(busStopsLayer.value); // 新增：切换校区时移除旧的 100m 站点

  try {
    const campusData = campusList.value.find(item => item.name === val);
    
    if (campusData && campusData.geometry) {
      // 清理旧图层
      if (geoJsonLayer) map.removeLayer(geoJsonLayer);
      if (centerMarker) map.removeLayer(centerMarker);
      
      const geoData = typeof campusData.geometry === 'string' 
        ? JSON.parse(campusData.geometry) 
        : campusData.geometry;

      // 1. 渲染粉色矢量边界
      geoJsonLayer = L.geoJSON(geoData, {
        coordsToLatLng: (coords) => new L.LatLng(coords[1], coords[0]),
        style: { 
          color: '#ef87be',      // 边界线条颜色
          weight: 4, 
          fillOpacity: 0.15, 
          fillColor: '#fab1a0'   // 填充颜色：浅粉橘
        }
      }).addTo(map);

      // 2. 添加中心点标记
      const center = geoJsonLayer.getBounds().getCenter();
      centerMarker = L.circleMarker(center, {
        radius: 8,
        fillColor: "#d63031",   // 中心点深粉色
        color: "#fff",
        weight: 2,
        fillOpacity: 1
      }).addTo(map)
        .bindPopup(`<b>${val}</b><br>校区中心点`)
        .openPopup();

      // 3. 视角缩放
      map.flyToBounds(geoJsonLayer.getBounds(), { padding: [50, 50], duration: 1.2 });
      
      stats.value = null; // 暂时清空统计
    }
  } catch (err) {
    console.error("渲染失败:", err);
  }
};


const busStopsLayer = ref(null); // 存储缓冲区内的多个站点图层

const bufferStops = ref([]); // 新增：用于存储缓冲区内的站点列表数据

const fetchBufferStats = async () => {
  if (!selectedCampus.value) return;
  
  try {
    // 调用接口获取详细站点列表
    const res = await axios.get(`http://localhost:5000/api/stats/university_buffer_details?name=${selectedCampus.value}`);
    bufferStops.value = res.data; // 将数据存入响应式变量

    // 地图渲染逻辑
    if (busStopsLayer.value) map.removeLayer(busStopsLayer.value);
    
    const markers = bufferStops.value.map(stop => {
      return L.circleMarker([stop.lat, stop.lng], {
        radius: 6,
        fillColor: "#ff5c8a",
        color: "#fff",
        weight: 1,
        fillOpacity: 0.8
      }).bindPopup(`站点: ${stop.stop_name}`);
    });

    busStopsLayer.value = L.layerGroup(markers).addTo(map);

    // 视角自动缩放以包含所有站点
    if (markers.length > 0) {
        const group = new L.featureGroup(markers);
        map.flyToBounds(group.getBounds().pad(0.2));
    }
  } catch (err) {
    console.error("统计详情获取失败:", err);
  }
};

onMounted(() => {
  initMap()
  getCampusList()
})
</script>

<style scoped>

/* 新增动画效果 */
.animate-fade-in {
  animation: fadeIn 0.5s ease-out;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.bus-info h3 {
  margin: 0 0 8px 0;
  color: #dd2b93;
  font-size: 1rem;
}

.bus-info p {
  margin: 4px 0;
  font-size: 0.8rem;
  color: #666;
}

/* 确保按钮宽度铺满 */
:deep(.el-button) {
  width: 100%;
  margin-left: 0 !important;
}

:global(html, body) {
  margin: 0;
  padding: 0;
  overflow: hidden;
  width: 100%;
  height: 100%;
  font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
}

/* 整体背景使用非常淡的渐变粉 */
.layout-wrapper {
  display: flex;
  height: 100vh;
  width: 100vw;
  background: linear-gradient(135deg, #fff5f6 0%, #feeaf0 100%);
}

/* 侧边栏：更加灵动 */
.sidebar {
  width: 18vw;
  min-width: 280px;
  background-color: rgba(255, 255, 255, 0.4); /* 半透明感 */
  backdrop-filter: blur(10px); /* 毛玻璃效果 */
  border-right: 1px solid rgba(255, 133, 161, 0.2);
  padding: 30px 20px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

/* 标题样式：更精致 */
.header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 15px;
  color: #d12687c3;
}

.header .logo-box {
  font-size: 30px;
  background: rgb(255, 255, 255);
  padding: 8px;
  border-radius: 12px;
  box-shadow: 0 4px 10px rgba(255, 92, 138, 0.2);
}

.header h2 {
  font-size: 1.5rem;
  letter-spacing: 1px;
}

/* 标签样式 */
.label {
  font-size: 1.1rem;
  font-weight: 600;
  color: #181818;
  margin-bottom: 8px;
  padding-left: 4px;
}

/* 重点：卡片容器化 */
.control-group, .stats-container {
  background: #ffe7ef;
  padding: 16px;
  border-radius: 16px;
  box-shadow: 0 6px 16px rgba(255, 182, 193, 0.15);
  border: 1px solid rgba(255, 255, 255, 0.8);
  margin-top: 5px;
}

/* Element Plus 组件深度美化 */
:deep(.el-select .el-input__wrapper) {
  border-radius: 10px !important;
  background-color: #fffafb !important;
  box-shadow: 0 0 0 1px #ffcad4 inset !important;
  padding: 8px 12px;
}

:deep(.el-button--primary) {
  background-color: #ff85a1 !important;
  border-color: #ff85a1 !important;
  border-radius: 10px;
  font-weight: 600;
}

:deep(.el-button--success) {
  background-color: #ffb3c1 !important;
  border-color: #ffb3c1 !important;
  border-radius: 10px;
  font-weight: 600;
}

/* 模拟图片中的“列表”展示项 */
.data-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px;
  background: #fff;
  border-radius: 12px;
  margin-top: 10px;
  border: 1px solid #feeef1;
  color: #666;
  font-size: 0.9rem;
}

.data-item i {
  color: #ff85a1;
}

/* 地图容器 */
.map-container {
  flex: 1;
  margin: 20px;
  border-radius: 24px; /* 更大的圆角 */
  border: 4px solid #ffffff; /* 白色粗边框模仿拍立得效果 */
  box-shadow: 0 10px 30px rgba(255, 133, 161, 0.2);
  overflow: hidden;
}

/* 统一按钮颜色：两个都使用深粉色 */
:deep(.el-button--primary) {
  background-color: #ffb2d7 !important; /* 加深颜色 */
  border-color: #ffc0d2 !important;
  border-radius: 10px;
  font-weight: 600;
  opacity: 1 !important;
}

/* 针对第二个按钮如果是 success 类型也强行覆盖颜色 */
:deep(.el-button--success) {
  background-color: #ffb2d7 !important; /* 加深颜色 */
  border-color: #ffc0d2 !important;
  border-radius: 10px;
  opacity: 1 !important;
}

/* 统计摘要样式 */
.summary-badge {
  background: #fff0f3;
  color: #ff5c8a;
  padding: 8px 12px;
  border-radius: 8px;
  font-weight: bold;
  font-size: 0.9rem;
  margin-bottom: 12px;
}

.summary-badge span {
  font-size: 1.2rem;
  margin: 0 4px;
}

/* 滚动列表样式 */
.stop-list {
  max-height: 200px; /* 限制高度防止侧边栏过长 */
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

/* 微调列表项样式 */
.stop-item {
  margin-top: 0 !important;
  padding: 8px 8px;
  transition: background 0.3s;
}

.stop-item:hover {
  background: #fff5f7;
}

.stop-name {
  font-size: 0.85rem;
  color: #555;
}

/* 自定义滚动条 */
.stop-list::-webkit-scrollbar {
  width: 4px;
}
.stop-list::-webkit-scrollbar-thumb {
  background: #ffcad4;
  border-radius: 10px;
}


</style>