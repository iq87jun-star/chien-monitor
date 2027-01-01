# 中だけで閉じた場所(ループバックだけ)を上げる。外へ出る口が無いので、試験が本物の業者やお試しのホストに触ることは起きない。ns.sh から呼ばれる
import fcntl, socket, struct
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); ifr = struct.pack("16sh", b"lo", 0); fl = struct.unpack("16sh", fcntl.ioctl(s, 0x8913, ifr))[1]
fcntl.ioctl(s, 0x8914, struct.pack("16sh", b"lo", fl | 0x1 | 0x40))
a = socket.socket(); a.bind(("127.0.0.1", 0)); a.listen(1); socket.create_connection(a.getsockname(), timeout=2).close(); print("loopback up; interfaces:", [n for _, n in socket.if_nameindex()])
