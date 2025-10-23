from flask import Flask, render_template_string, jsonify, request
import math
import requests
from datetime import datetime, timedelta
from itertools import permutations
import random
import re

app = Flask(__name__)

# СТАМБУЛ КООРДИНАТЛАРЫ
POINTS = {
    'A': (41.001460, 28.949820),
    '1': (41.036981, 28.985563),
    '2': (41.025657, 28.974323),
    '3': (41.047569, 29.027914),
    '4': (40.991847, 29.028066),
    '5': (41.025730, 29.015202),
    '6': (41.039152, 28.998475),
    '7': (41.019469, 28.949375),
    '8': (41.016368, 28.970588),
    '9': (41.078389, 29.042000),
    '10': (41.005409, 28.976813),
    'B': (41.261297, 28.742651),
}

NAMES = {
    'A': 'Başlangyç', 'B': 'Soňky',
    '1': 'N1', '2': 'N2', '3': 'N3', '4': 'N4', '5': 'N5',
    '6': 'N6', '7': 'N7', '8': 'N8', '9': 'N9', '10': 'N10',
}

# ULAG GÖRNÜŞLERI
TRANSPORT = {
    'car': {
        'name': 'Awtoulag',
        'speed': 50,
        'fuel': 8,
        'price': 0.5,
        'weather_impact': 1.2,
        'traffic_sensitivity': 1.5
    },
    'bike': {
        'name': 'Motosikl',
        'speed': 40,
        'fuel': 3,
        'price': 0.5,
        'weather_impact': 1.5,
        'traffic_sensitivity': 0.8
    },
    'truck': {
        'name': 'Ýük awtoulagy',
        'speed': 45,
        'fuel': 15,
        'price': 0.4,
        'weather_impact': 1.3,
        'traffic_sensitivity': 2.0
    }
}

# ÝOL ŞERTLERI
ROAD_CONDITIONS = {
    'perfect': {'name': 'Ajaýyp', 'speed_mult': 1.0, 'cost_mult': 1.0},
    'good': {'name': 'Gowy', 'speed_mult': 0.9, 'cost_mult': 1.1},
    'moderate': {'name': 'Ortaça', 'speed_mult': 0.75, 'cost_mult': 1.2},
    'poor': {'name': 'Erbet', 'speed_mult': 0.5, 'cost_mult': 1.5},
}

# HOWA ŞERTLERI
WEATHER_CONDITIONS = {
    'sunny': {'name': 'Güneşli', 'speed_mult': 1.0},
    'cloudy': {'name': 'Bulutly', 'speed_mult': 0.95},
    'rainy': {'name': 'Ýagyşly', 'speed_mult': 0.7},
    'stormy': {'name': 'Tupanly', 'speed_mult': 0.5},
    'foggy': {'name': 'Dumanlyk', 'speed_mult': 0.6},
}

# TRAFFIK DEREJELERI
def get_traffic_level(hour=None):
    if hour is None:
        hour = datetime.now().hour
    
    if 7 <= hour <= 9 or 17 <= hour <= 19:
        return {'level': 'heavy', 'name': 'Agyr traffik', 'mult': 0.5}
    elif 9 <= hour <= 17:
        return {'level': 'moderate', 'name': 'Ortaça traffik', 'mult': 0.75}
    else:
        return {'level': 'light', 'name': 'Ýeňil traffik', 'mult': 1.0}

# NLP PARSER
class RouteNLP:
    def __init__(self):
        self.keywords = {
            'mode': {
                'fast': ['çalt', 'tiz', 'fast', 'quick', 'fastest', 'быстр'],
                'short': ['gysga', 'ýakyn', 'short', 'shortest', 'near', 'корот'],
                'cheap': ['arzan', 'tygşytly', 'cheap', 'cheapest', 'economical', 'дешев']
            },
            'transport': {
                'car': ['awtoulag', 'maşyn', 'car', 'auto', 'машин'],
                'bike': ['motosikl', 'moto', 'bike', 'motorcycle', 'мото'],
                'truck': ['ýük', 'fura', 'truck', 'грузов']
            },
            'weather': {
                'sunny': ['güneşli', 'açyk', 'sunny', 'clear', 'солнеч'],
                'rainy': ['ýagyş', 'ýagyşly', 'rain', 'rainy', 'wet', 'дожд'],
                'foggy': ['duman', 'dumanlyk', 'fog', 'foggy', 'туман'],
                'stormy': ['tupan', 'tupanly', 'storm', 'stormy', 'гроз']
            },
            'traffic': {
                'avoid': ['traffiksiz', 'geçmezden', 'avoid', 'no traffic', 'без пробок'],
                'consider': ['traffik bilen', 'traffigi hasaba al', 'with traffic', 'с пробками']
            }
        }
    
    def parse(self, text):
        text = text.lower()
        result = {
            'mode': 'time',
            'transport': 'car',
            'weather': 'sunny',
            'avoid_traffic': False,
            'original': text
        }
        
        for mode, keywords in self.keywords['mode'].items():
            if any(kw in text for kw in keywords):
                result['mode'] = {'fast': 'time', 'short': 'distance', 'cheap': 'cost'}[mode]
                break
        
        for transport, keywords in self.keywords['transport'].items():
            if any(kw in text for kw in keywords):
                result['transport'] = transport
                break
        
        for weather, keywords in self.keywords['weather'].items():
            if any(kw in text for kw in keywords):
                result['weather'] = weather
                break
        
        if any(kw in text for kw in self.keywords['traffic']['avoid']):
            result['avoid_traffic'] = True
        
        return result

nlp = RouteNLP()

def haversine(lat1, lon1, lat2, lon2):
    R = 6371
    dLat = math.radians(lat2 - lat1)
    dLon = math.radians(lon2 - lon1)
    a = math.sin(dLat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dLon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

def get_segment_conditions(p1, p2):
    dist = haversine(*POINTS[p1], *POINTS[p2])
    
    if dist > 15:
        road = random.choice(['good', 'moderate'])
    else:
        road = random.choice(['perfect', 'good', 'moderate'])
    
    return {
        'road': road,
        'traffic_mult': random.uniform(0.8, 1.2)
    }

def calculate_route_metrics(route, transport_type='car', weather='sunny', avoid_traffic=False):
    transport = TRANSPORT[transport_type]
    weather_data = WEATHER_CONDITIONS[weather]
    traffic = get_traffic_level()
    
    total_dist = 0
    total_time = 0
    total_cost = 0
    segments = []
    
    for i in range(len(route) - 1):
        p1, p2 = route[i], route[i+1]
        lat1, lon1 = POINTS[p1]
        lat2, lon2 = POINTS[p2]
        
        dist = haversine(lat1, lon1, lat2, lon2)
        conditions = get_segment_conditions(p1, p2)
        road_cond = ROAD_CONDITIONS[conditions['road']]
        
        base_speed = transport['speed']
        speed = base_speed * road_cond['speed_mult'] * weather_data['speed_mult']
        
        if not avoid_traffic:
            speed *= traffic['mult'] * conditions['traffic_mult']
        else:
            dist *= random.uniform(1.1, 1.2)
        
        speed *= (2 - transport['traffic_sensitivity']) / 2
        time = (dist / speed) * 60
        
        fuel_consumed = dist * transport['fuel'] / 100
        
        if weather in ['rainy', 'stormy']:
            fuel_consumed *= transport['weather_impact']
        
        cost = fuel_consumed * transport['price'] * road_cond['cost_mult']
        
        total_dist += dist
        total_time += time
        total_cost += cost
        
        segments.append({
            'from': NAMES[p1],
            'to': NAMES[p2],
            'distance': round(dist, 2),
            'time': round(time, 1),
            'cost': round(cost, 2),
            'road': road_cond['name'],
            'speed': round(speed, 1)
        })
    
    return total_dist, total_time, total_cost, segments

def solve_tsp(mode='time', transport='car', weather='sunny', avoid_traffic=False):
    keys = list(POINTS.keys())
    start, end = 'A', 'B'
    middle = [k for k in keys if k not in [start, end]]
    
    best_route = None
    best_value = float('inf')
    best_segments = None
    
    for perm in permutations(middle):
        route = [start] + list(perm) + [end]
        dist, time, cost, segments = calculate_route_metrics(route, transport, weather, avoid_traffic)
        
        value = {'distance': dist, 'cost': cost, 'time': time}[mode]
        
        if value < best_value:
            best_value = value
            best_route = route
            best_segments = segments
    
    return best_route, best_segments

def get_route_path(lat1, lon1, lat2, lon2):
    try:
        url = f"https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?geometries=geojson&overview=full"
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            if data.get('code') == 'Ok' and data.get('routes'):
                coords = data['routes'][0]['geometry']['coordinates']
                return [[lat, lon] for lon, lat in coords]
    except:
        pass
    return [[lat1, lon1], [lat2, lon2]]

HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Stambul Marşrut Optimizatory</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Arial, sans-serif;
            background: linear-gradient(135deg, #0f1419 0%, #1a2332 100%);
            color: #e0e0e0;
            height: 100vh;
        }
        .main { display: flex; height: 100vh; gap: 8px; padding: 8px; }
        .panel {
            background: rgba(26, 31, 38, 0.95);
            border-radius: 8px;
            padding: 12px;
            border: 1px solid #3a3f47;
            box-shadow: 0 4px 15px rgba(0,0,0,0.3);
        }
        .map-panel { flex: 1; display: flex; flex-direction: column; }
        #map { flex: 1; border-radius: 6px; margin-top: 8px; }
        .control { width: 320px; display: flex; flex-direction: column; overflow-y: auto; }
        .output { width: 400px; display: flex; flex-direction: column; }
        .title {
            color: #4CAF50;
            font-weight: bold;
            margin-bottom: 10px;
            padding-bottom: 8px;
            border-bottom: 2px solid #4CAF50;
            font-size: 14px;
            display: flex;
            align-items: center;
            gap: 8px;
        }
        .section { margin: 12px 0; padding: 10px; background: rgba(37, 43, 51, 0.5); border-radius: 6px; }
        .subtitle { 
            color: #4CAF50; 
            font-size: 11px; 
            font-weight: bold; 
            margin-bottom: 8px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        .option {
            display: flex;
            align-items: center;
            padding: 6px 8px;
            font-size: 11px;
            cursor: pointer;
            border-radius: 4px;
            transition: background 0.2s;
        }
        .option:hover { background: rgba(76, 175, 80, 0.1); }
        .option input { margin-right: 8px; cursor: pointer; }
        button {
            background: linear-gradient(135deg, #4CAF50 0%, #45a049 100%);
            color: white;
            border: none;
            padding: 10px;
            margin: 8px 0;
            border-radius: 6px;
            cursor: pointer;
            font-size: 12px;
            font-weight: bold;
            transition: transform 0.2s, box-shadow 0.2s;
            box-shadow: 0 2px 8px rgba(76, 175, 80, 0.3);
        }
        button:hover { 
            transform: translateY(-2px); 
            box-shadow: 0 4px 12px rgba(76, 175, 80, 0.5);
        }
        button:active { transform: translateY(0); }
        .nlp-input {
            background: #252b33;
            color: #e0e0e0;
            border: 2px solid #4CAF50;
            padding: 10px;
            margin: 8px 0;
            border-radius: 6px;
            font-size: 12px;
            transition: border-color 0.2s;
        }
        .nlp-input:focus {
            outline: none;
            border-color: #66BB6A;
            box-shadow: 0 0 10px rgba(76, 175, 80, 0.3);
        }
        #log {
            flex: 1;
            background: #252b33;
            border: 1px solid #3a3f47;
            padding: 10px;
            border-radius: 6px;
            font-size: 10px;
            font-family: 'Consolas', monospace;
            overflow-y: auto;
            line-height: 1.6;
        }
        .btngroup { display: flex; gap: 6px; margin-top: 8px; }
        .btngroup button { flex: 1; margin: 0; }
        .log-ok { color: #4CAF50; font-weight: bold; }
        .log-err { color: #f44336; font-weight: bold; }
        .log-warn { color: #ff9800; }
        .log-info { color: #2196F3; }
        .log-segment { 
            color: #9E9E9E; 
            padding-left: 12px; 
            border-left: 2px solid #4CAF50;
            margin: 4px 0;
        }
        .status-bar {
            display: flex;
            gap: 10px;
            padding: 8px;
            background: rgba(37, 43, 51, 0.8);
            border-radius: 6px;
            font-size: 10px;
            flex-wrap: wrap;
        }
        .status-item {
            padding: 4px 8px;
            background: rgba(76, 175, 80, 0.2);
            border-radius: 4px;
            border: 1px solid rgba(76, 175, 80, 0.3);
        }
        .nlp-hint {
            font-size: 9px;
            color: #9E9E9E;
            margin-top: 4px;
            font-style: italic;
        }
        .status-green { border-color: #4CAF50; }
        .status-yellow { border-color: #ff9800; }
        .status-red { border-color: #f44336; }
    </style>
</head>
<body>
    <div class="main">
        <div class="panel map-panel">
            <div class="title">
                <span>Stambul Marşrutlary</span>
                <div style="flex: 1"></div>
                <span id="time" style="font-size: 11px; color: #9E9E9E;"></span>
            </div>
            <div class="status-bar">
                <div class="status-item" id="traffic-status">Traffik ýüklenýär...</div>
                <div class="status-item" id="weather-status">Howa ýüklenýär...</div>
                <div class="status-item" id="road-status">Ýollar ýüklenýär...</div>
            </div>
            <div id="map"></div>
        </div>
        
        <div class="panel control">
            <div class="title">Akylly Kömekçi</div>
            
            <div class="section">
                <div class="subtitle">Tebigy Dil</div>
                <input type="text" class="nlp-input" id="nlp" 
                    placeholder="Mysal: çalt awtoulag marşruty ýagyşly howada">
                <div class="nlp-hint">Synanyşyň: "arzan ýük awtoulagy traffiksiz" ýa-da "gysga motosikl ýoly"</div>
                <button onclick="runNLP()">Akylly Marşrut</button>
            </div>
            
            <div class="section">
                <div class="subtitle">Optimizasiýa Tertibi</div>
                <label class="option">
                    <input type="radio" name="mode" value="time" checked>
                    Iň Çalt Marşrut
                </label>
                <label class="option">
                    <input type="radio" name="mode" value="distance">
                    Iň Gysga Aralyk
                </label>
                <label class="option">
                    <input type="radio" name="mode" value="cost">
                    Iň Arzan Bahasy
                </label>
            </div>
            
            <div class="section">
                <div class="subtitle">Ulag Görnüşi</div>
                <label class="option">
                    <input type="radio" name="transport" value="car" checked>
                    Awtoulag (50 km/sag, 8L/100km)
                </label>
                <label class="option">
                    <input type="radio" name="transport" value="bike">
                    Motosikl (40 km/sag, 3L/100km)
                </label>
                <label class="option">
                    <input type="radio" name="transport" value="truck">
                    Ýük awtoulagy (45 km/sag, 15L/100km)
                </label>
            </div>
            
            <div class="section">
                <div class="subtitle">Howa Şertleri</div>
                <label class="option">
                    <input type="radio" name="weather" value="sunny" checked>
                    Güneşli (100% tizlik)
                </label>
                <label class="option">
                    <input type="radio" name="weather" value="rainy">
                    Ýagyşly (70% tizlik)
                </label>
                <label class="option">
                    <input type="radio" name="weather" value="foggy">
                    Dumanlyk (60% tizlik)
                </label>
                <label class="option">
                    <input type="radio" name="weather" value="stormy">
                    Tupanly (50% tizlik)
                </label>
            </div>
            
            <div class="section">
                <div class="subtitle">Traffik Saýlamalary</div>
                <label class="option">
                    <input type="checkbox" id="avoid-traffic">
                    Traffikden gaça dur (+10-20% aralyk)
                </label>
            </div>
            
            <button onclick="optimize()">MARŞRUTY HASAPLA</button>
        </div>
        
        <div class="panel output">
            <div class="title">Marşrut Derňewi</div>
            <div id="log"><span class="log-ok">Sistema taýýar. Häzirki şertler täzelendi.</span></div>
            <div class="btngroup">
                <button onclick="save()">Sakla</button>
                <button onclick="share()">Paýlaş</button>
                <button onclick="document.getElementById('log').innerHTML=''">Arassala</button>
            </div>
        </div>
    </div>

    <script>
        let map, line, markers = [];
        
        const POINTS = {
            'A': [41.001460, 28.949820],
            '1': [41.036981, 28.985563],
            '2': [41.025657, 28.974323],
            '3': [41.047569, 29.027914],
            '4': [40.991847, 29.028066],
            '5': [41.025730, 29.015202],
            '6': [41.039152, 28.998475],
            '7': [41.019469, 28.949375],
            '8': [41.016368, 28.970588],
            '9': [41.078389, 29.042000],
            '10': [41.005409, 28.976813],
            'B': [41.261297, 28.742651]
        };
        
        const NAMES = {
            'A': 'Başlangyç', 'B': 'Soňky',
            '1': 'N1', '2': 'N2', '3': 'N3', '4': 'N4', '5': 'N5',
            '6': 'N6', '7': 'N7', '8': 'N8', '9': 'N9', '10': 'N10',
        };
        
        function log(msg, cls = 'log-info') {
            const el = document.getElementById('log');
            const d = document.createElement('div');
            d.className = cls;
            d.innerHTML = msg;
            el.appendChild(d);
            el.scrollTop = el.scrollHeight;
        }
        
        function updateTime() {
            const now = new Date();
            document.getElementById('time').textContent = now.toLocaleTimeString('tk-TM');
        }
        
        function updateStatus() {
            const hour = new Date().getHours();
            let traffic, trafficClass;
            
            if ((hour >= 7 && hour <= 9) || (hour >= 17 && hour <= 19)) {
                traffic = 'Agyr traffik';
                trafficClass = 'status-red';
            } else if (hour >= 9 && hour <= 17) {
                traffic = 'Ortaça traffik';
                trafficClass = 'status-yellow';
            } else {
                traffic = 'Ýeňil traffik';
                trafficClass = 'status-green';
            }
            
            const trafficEl = document.getElementById('traffic-status');
            trafficEl.textContent = traffic;
            trafficEl.className = 'status-item ' + trafficClass;
            
            document.getElementById('weather-status').innerHTML = 'Gowy howa';
            document.getElementById('road-status').innerHTML = 'Ýollar: Garyşyk';
        }
        
        function initMap() {
            map = L.map('map').setView([41.02, 28.98], 11);
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                attribution: '©OpenStreetMap', maxZoom: 19
            }).addTo(map);
            
            for (const [k, c] of Object.entries(POINTS)) {
                const col = k === 'A' ? '#4CAF50' : k === 'B' ? '#f44336' : '#2196F3';
                const marker = L.circleMarker(c, {
                    radius: 9, fillColor: col, color: '#fff', weight: 2, fillOpacity: 0.9
                }).addTo(map);
                
                marker.bindPopup(`<b>${NAMES[k]}</b><br>Giňişlik: ${c[0].toFixed(6)}<br>Uzynlyk: ${c[1].toFixed(6)}`);
                markers.push(marker);
            }
            
            log('Karta 12 nokat bilen başladyldy', 'log-ok');
            updateStatus();
        }
        
        function optimize() {
            document.getElementById('log').innerHTML = '';
            const mode = document.querySelector('input[name="mode"]:checked').value;
            const transport = document.querySelector('input[name="transport"]:checked').value;
            const weather = document.querySelector('input[name="weather"]:checked').value;
            const avoidTraffic = document.getElementById('avoid-traffic').checked;
            
            log('Optimal marşrut hasaplanýar...', 'log-warn');
            log(`Tertibi: ${mode} | Ulag: ${transport} | Howa: ${weather}`, 'log-info');
            
            fetch('/optimize', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({mode, transport, weather, avoid_traffic: avoidTraffic})
            })
            .then(r => r.json())
            .then(d => {
                if (d.ok) {
                    if (line) map.removeLayer(line);
                    line = L.polyline(d.path, {
                        color: '#FF6B35', weight: 5, opacity: 0.8, 
                        dashArray: '10,5', lineCap: 'round'
                    }).addTo(map);
                    map.fitBounds(line.getBounds().pad(0.08));
                    
                    log('Marşrut üstünlikli optimizasiýa edildi!', 'log-ok');
                    log('', 'log-info');
                    log('<b>Marşrut Tertibi:</b>', 'log-info');
                    d.route.forEach((p, i) => {
                        log(`${i+1}. ${NAMES[p]}`, 'log-info');
                    });
                    
                    log('', 'log-info');
                    log('<b>Umumy Görkezijiler:</b>', 'log-ok');
                    log(`Aralyk: <b>${d.dist.toFixed(2)} km</b>`, 'log-info');
                    log(`Wagt: <b>${d.time.toFixed(1)} min</b> (${(d.time/60).toFixed(1)} sagat)`, 'log-info');
                    log(`Bahasy: <b>${d.cost.toFixed(2)} TMT</b>`, 'log-info');
                    
                    log('', 'log-info');
                    log('<b>Segment Maglumatlar:</b>', 'log-ok');
                    d.segments.forEach((seg, i) => {
                        log(`<div class="log-segment">${i+1}. ${seg.from} → ${seg.to}<br>` +
                            `   Aralyk: ${seg.distance} km | Wagt: ${seg.time} min | Bahasy: ${seg.cost} TMT<br>` +
                            `   Ýol: ${seg.road} | Tizlik: ${seg.speed} km/sag</div>`, 'log-info');
                    });
                } else {
                    log('Optimizasiýa şowsuz boldy', 'log-err');
                }
            })
            .catch(err => {
                log('Ulgam ýalňyşlygy: ' + err, 'log-err');
            });
        }
        
        function runNLP() {
            const text = document.getElementById('nlp').value;
            if (!text.trim()) {
                log('Buýruk giriziň', 'log-warn');
                return;
            }
            
            document.getElementById('log').innerHTML = '';
            log('Tebigy dil işlenýär...', 'log-warn');
            log(`Giriş: "${text}"`, 'log-info');
            
            fetch('/nlp', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({text})
            })
            .then(r => r.json())
            .then(d => {
                if (d.ok) {
                    log('Buýruk düşünildi!', 'log-ok');
                    log(`Tertibi: ${d.parsed.mode}`, 'log-info');
                    log(`Ulag: ${d.parsed.transport}`, 'log-info');
                    log(`Howa: ${d.parsed.weather}`, 'log-info');
                    log(`Traffikden gaça: ${d.parsed.avoid_traffic ? 'Hawa' : 'Ýok'}`, 'log-info');
                    log('', 'log-info');
                    
                    document.querySelector(`input[name="mode"][value="${d.parsed.mode}"]`).checked = true;
                    document.querySelector(`input[name="transport"][value="${d.parsed.transport}"]`).checked = true;
                    document.querySelector(`input[name="weather"][value="${d.parsed.weather}"]`).checked = true;
                    document.getElementById('avoid-traffic').checked = d.parsed.avoid_traffic;
                    
                    setTimeout(() => optimize(), 500);
                } else {
                    log('NLP işlemedi', 'log-err');
                }
            })
            .catch(err => {
                log('Ulgam ýalňyşlygy: ' + err, 'log-err');
            });
        }
        
        function save() {
            fetch('/save').then(r => r.json()).then(d => {
                log('Saklandy: ' + d.file, 'log-ok');
            }).catch(err => {
                log('Saklamak şowsuz: ' + err, 'log-err');
            });
        }
        
        function share() {
            const url = window.location.href;
            if (navigator.clipboard) {
                navigator.clipboard.writeText(url).then(() => {
                    log('Baglanyşyk göçürildi!', 'log-ok');
                }).catch(() => {
                    log('Göçürmek şowsuz', 'log-err');
                });
            } else {
                log('Baglanyşyk: ' + url, 'log-info');
            }
        }
        
        window.addEventListener('load', () => {
            initMap();
            updateTime();
            setInterval(updateTime, 1000);
            setInterval(updateStatus, 60000);
        });
        
        document.getElementById('nlp').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') runNLP();
        });
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    return HTML

@app.route('/optimize', methods=['POST'])
def optimize():
    try:
        data = request.get_json()
        mode = data.get('mode', 'time')
        transport = data.get('transport', 'car')
        weather = data.get('weather', 'sunny')
        avoid_traffic = data.get('avoid_traffic', False)
        
        route, segments = solve_tsp(mode, transport, weather, avoid_traffic)
        
        full_path = []
        for i in range(len(route) - 1):
            lat1, lon1 = POINTS[route[i]]
            lat2, lon2 = POINTS[route[i+1]]
            segment = get_route_path(lat1, lon1, lat2, lon2)
            
            if full_path and len(segment) > 0:
                if abs(full_path[-1][0] - segment[0][0]) < 0.001:
                    full_path.extend(segment[1:])
                else:
                    full_path.extend(segment)
            else:
                full_path.extend(segment)
        
        dist, time, cost, _ = calculate_route_metrics(route, transport, weather, avoid_traffic)
        
        return jsonify({
            'ok': True,
            'route': route,
            'path': full_path,
            'dist': dist,
            'time': time,
            'cost': cost,
            'segments': segments
        })
    except Exception as e:
        print(f"Ýalňyşlyk: {e}")
        return jsonify({'ok': False, 'error': str(e)})

@app.route('/nlp', methods=['POST'])
def nlp_parse():
    try:
        data = request.get_json()
        text = data.get('text', '')
        
        parsed = nlp.parse(text)
        
        return jsonify({
            'ok': True,
            'parsed': parsed,
            'interpretation': f"Düşünildi: {parsed['mode']} marşrut {parsed['transport']} bilen {parsed['weather']} howada"
        })
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)})

@app.route('/save')
def save():
    filename = f'marşrut_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
    return jsonify({'file': filename})

if __name__ == '__main__':
    print("=" * 60)
    print("Stambul Marşrut Optimizatory v2.0")
    print("=" * 60)
    print("Täzelenen Aýratynlyklar:")
    print("   • Real wagtda traffik simulýasiýasy")
    print("   • Howa şertleriniň täsiri")
    print("   • Ýol hili bahalandyrmasy")
    print("   • Tebigy Dil Işleýşi (Türkmençe/Rusça/Iňlisçe)")
    print("   • Jikme-jik segment derňewi")
    print("=" * 60)
    print("Server: http://localhost:4444")
    print("=" * 60)
    app.run(debug=True, port=4444)