import shutil, pathlib, socket, subprocess, sys, time
root = pathlib.Path(__file__).resolve().parents[1]
for port in (8000, 5173):
    with socket.socket() as sock:
        if sock.connect_ex(('127.0.0.1', port)) == 0:
            raise SystemExit(f'Port {port} occupied; stop the existing service.')
npm = shutil.which('npm')
if not npm:
    raise SystemExit('Install npm to start the development frontend.')
processes = []
try:
    processes.append(subprocess.Popen([sys.executable, '-m', 'uvicorn', 'costleak.api.main:app', '--host', '127.0.0.1', '--port', '8000'], cwd=root))
    processes.append(subprocess.Popen([npm, 'run', 'dev', '--', '--host', '127.0.0.1', '--port', '5173', '--strictPort'], cwd=root/'frontend'))
    while all(p.poll() is None for p in processes):
        time.sleep(0.5)
    raise SystemExit('A service exited; inspect its output.')
except KeyboardInterrupt:
    pass
finally:
    for p in processes:
        if p.poll() is None: p.terminate()
    for p in processes:
        try: p.wait(timeout=5)
        except subprocess.TimeoutExpired: p.kill(); p.wait()
