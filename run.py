"""Start the classroom locally, optionally sharing it on one private LAN interface."""
import argparse
import ipaddress
import os
from pathlib import Path
import socket
import webbrowser
import threading
import time
from urllib.request import build_opener, ProxyHandler

import uvicorn

ROOT = Path(__file__).resolve().parent
NETWORKS = [ipaddress.ip_network(cidr) for cidr in ("192.168.0.0/16","10.0.0.0/8","172.16.0.0/12")]

def local_ips():
    try:
        hosts = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        return []
    return sorted(set(ip for ip in hosts if any(ipaddress.ip_address(ip) in subnet for subnet in NETWORKS)),
                  key=lambda x: (not x.startswith("192.168."),x))

def open_ready(url):
    http=build_opener(ProxyHandler({}))
    for _ in range(75):
        try:
            with http.open(url+"api/v1/health",timeout=1) as r:
                if r.status==200:
                    webbrowser.open(url+"web/")
                    return
        except OSError:
            time.sleep(.4)

def start():
    parser=argparse.ArgumentParser()
    parser.add_argument("--lan",nargs="?",const="auto",help="Serve one private Wi-Fi address as well as localhost")
    parser.add_argument("--port",type=int,default=8137)
    parser.add_argument("--open",action="store_true")
    args=parser.parse_args()
    for entry in ("web/dist/index.html","mobile/dist/build/h5/index.html"):
        if not (ROOT/entry).is_file():
            raise SystemExit("缺少网页构建文件，请先运行 build.cmd")
    hosts=["127.0.0.1"]
    if args.lan:
        ips=local_ips()
        if args.lan!="auto" and args.lan not in ips:
            raise SystemExit("请指定本机局域网地址。可选地址为 "+", ".join(ips))
        if ips:
            hosts.append(ips[0] if args.lan=="auto" else args.lan)
        else:
            print("没有找到局域网地址，手机请连接同一 Wi-Fi 后重启。")
    sockets=[]
    local=f"http://127.0.0.1:{args.port}/"
    try:
        for host in hosts:
            sock=socket.socket()
            try:
                sock.bind((host,args.port))
            except OSError as err:
                sock.close()
                if host=="127.0.0.1":
                    raise SystemExit(f"本地端口不可用。若已启动，请打开 {local} 或指定其他 --port。 {err}")
                print("无法绑定局域网，保留本机服务。",err)
                continue
            sockets.append(sock)
        if len(sockets)>1:
            origin=f"http://{hosts[-1]}:{args.port}"
            os.environ["CLASSROOM_PUBLIC_URL"]=origin
            print("同一 Wi-Fi 手机入口",origin+"/m/")
            print("仅用于可信内网的模拟授课，不要录入真实学生信息。")
        print("电脑入口",local+"web/","   按 Ctrl+C 停止服务")
        if args.open:
            threading.Thread(target=open_ready,args=(local,),daemon=True).start()
        config=uvicorn.Config("server.main:app",port=args.port,access_log=False,proxy_headers=False)
        uvicorn.Server(config).run(sockets=sockets)
    finally:
        for sock in sockets:sock.close()

if __name__=="__main__":
    start()
