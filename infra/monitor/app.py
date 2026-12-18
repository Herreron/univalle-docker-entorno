import os
import platform
import socket
import time

import psutil
from flask import Flask, jsonify, render_template

app = Flask(__name__)
port = int(os.environ.get('PORT', '8000'))


def bytes_to_mb(value):
    # Convierte bytes a megabytes para mostrarlos en el frontend.
    return round(value / (1024 * 1024), 2)


def bytes_to_gb(value):
    # Convierte bytes a gigabytes.
    return round(value / (1024 * 1024 * 1024), 2)


def get_process_sort_key(process):
    # Ordena primero por memoria y luego por CPU.
    memory = process.get('memory_percent')
    cpu = process.get('cpu_percent')
    if memory is None:
        memory = 0.0
    if cpu is None:
        cpu = 0.0
    return (memory, cpu)


def collect_processes():
    # Recolecta hasta 8 procesos visibles, manejando procesos que desaparecen.
    processes = []
    for process in psutil.process_iter(['pid', 'name', 'status', 'cpu_percent', 'memory_percent']):
        try:
            info = process.info
            processes.append({
                'pid': info['pid'],
                'name': info['name'],
                'status': info['status'],
                'cpu_percent': info['cpu_percent'],
                'memory_percent': info['memory_percent']
            })
        except psutil.NoSuchProcess:
            continue
        except psutil.AccessDenied:
            continue

    processes.sort(key=get_process_sort_key, reverse=True)
    return processes[:8]


@app.route('/')
def index():
    # Renderiza el dashboard web.
    return render_template('index.html')


@app.route('/health')
def health():
    # Endpoint de salud para verificar que el servicio responde.
    return jsonify({'status': 'ok', 'service': 'os-monitor'})


@app.route('/api/metrics')
def metrics():
    # Recolecta métricas del sistema operativo y las devuelve en JSON.
    boot_time = psutil.boot_time()
    uptime_seconds = int(time.time() - boot_time)

    load_avg = os.getloadavg()
    memory = psutil.virtual_memory()
    swap = psutil.swap_memory()
    disk = psutil.disk_usage('/')
    network = psutil.net_io_counters()

    physical_cores = psutil.cpu_count(logical=False)
    if physical_cores is None:
        physical_cores = 0

    per_core = psutil.cpu_percent(interval=0.2, percpu=True)
    total_cpu = sum(per_core) / len(per_core)
    total_cpu = round(total_cpu, 1)

    data = {
        'system': {
            'hostname': socket.gethostname(),
            'os': platform.system(),
            'release': platform.release(),
            'architecture': platform.machine(),
            'uptime_seconds': uptime_seconds,
            'load_avg': {
                '1m': round(load_avg[0], 2),
                '5m': round(load_avg[1], 2),
                '15m': round(load_avg[2], 2)
            }
        },
        'cpu': {
            'percent_total': total_cpu,
            'logical_cores': psutil.cpu_count(logical=True),
            'physical_cores': physical_cores,
            'per_core': per_core
        },
        'memory': {
            'total_gb': bytes_to_gb(memory.total),
            'used_gb': bytes_to_gb(memory.used),
            'available_gb': bytes_to_gb(memory.available),
            'percent': memory.percent
        },
        'swap': {
            'total_gb': bytes_to_gb(swap.total),
            'used_gb': bytes_to_gb(swap.used),
            'percent': swap.percent
        },
        'disk': {
            'total_gb': bytes_to_gb(disk.total),
            'used_gb': bytes_to_gb(disk.used),
            'free_gb': bytes_to_gb(disk.free),
            'percent': disk.percent
        },
        'network': {
            'bytes_sent_mb': bytes_to_mb(network.bytes_sent),
            'bytes_recv_mb': bytes_to_mb(network.bytes_recv)
        },
        'processes': collect_processes()
    }

    return jsonify(data)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=port)
