from router import Router
from packet import Packet
import json
class DVrouter(Router):
    inf = 16
    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        self.interfaces = {}
        self.neighbor_dvs = {}
        self.routes = {self.addr: (0, self.addr, None)}
        self.dv = {self.addr: 0}
    def handle_packet(self, port, packet):
        if packet.is_traceroute:
            if packet.dst_addr in self.routes:
                cost, next_hop, out_port = self.routes[packet.dst_addr]
                if cost < self.inf and out_port is not None:
                    self.send(out_port, packet)
        else:
            if port not in self.interfaces or packet.src_addr != self.interfaces[port][0]:
                return
            rec_dv = json.loads(packet.content)
            if self.neighbor_dvs.get(port) != rec_dv:
                self.neighbor_dvs[port] = rec_dv
                if self.update_routes():
                    self.broadcast()
    def handle_new_link(self, port, endpoint, cost):
        if port in self.interfaces and self.interfaces[port][0] != endpoint:
            self.neighbor_dvs.pop(port, None)
        self.interfaces[port] = (endpoint, cost)
        self.update_routes()
        self.broadcast()
    def handle_remove_link(self, port):
        if port in self.interfaces:
            self.interfaces.pop(port)
            self.neighbor_dvs.pop(port, None)
            if self.update_routes():
                self.broadcast()
    def handle_time(self, time_ms):
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self.broadcast()
    def update_routes(self):
        dests = {self.addr}
        for ep, cost in self.interfaces.values():
            dests.add(ep)
        for ndv in self.neighbor_dvs.values():
            for d in ndv:
                dests.add(d)
        new_routes = {self.addr: (0, self.addr, None)}
        new_dv = {self.addr: 0}
        sorted_ifaces = sorted(self.interfaces.items())
        for d in dests:
            if d == self.addr:
                continue
            min_cost = self.inf
            min_nh = None
            min_port = None
            for port, (nbr, link_cost) in sorted_ifaces:
                if nbr == d and link_cost < min_cost:
                    min_cost = link_cost
                    min_nh = nbr
                    min_port = port
                ndv = self.neighbor_dvs.get(port)
                if ndv is not None and d in ndv:
                    c = link_cost + ndv[d]
                    if c < min_cost:
                        min_cost = c
                        min_nh = nbr
                        min_port = port
            if min_cost < self.inf:
                new_routes[d] = (min_cost, min_nh, min_port)
                new_dv[d] = min_cost
        changed = (new_routes != self.routes)
        self.routes = new_routes
        self.dv = new_dv
        return changed
    def broadcast(self):
        for port, (nbr, link_cost) in self.interfaces.items():
            adv_dv = {}
            for d, c in self.dv.items():
                nh = self.routes.get(d, (None, None, None))[1]
                if nh == nbr and d != nbr:
                    adv_dv[d] = self.inf
                else:
                    adv_dv[d] = c
            pkt = Packet(Packet.ROUTING, self.addr, nbr, json.dumps(adv_dv))
            self.send(port, pkt)
    def __repr__(self):
        return f"DVrouter(addr={self.addr}, routes={self.routes})"
