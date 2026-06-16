from zeroconf import ServiceInfo, Zeroconf
import ipaddress
import os
import socket
import asyncio

class MDNSService:
    # Shared Zeroconf instance
    zeroconf = Zeroconf()
    # Service parameters
    instance = "VoiceAPI"
    type_ = "_http._tcp.local."
    port = 8000

    @classmethod
    def get_local_ip(cls) -> str:
        """Return an IPv4 address reachable from another device on the LAN."""
        candidates: list[str] = []

        env_ip = os.getenv("VOICE_API_HOST_IP")
        if env_ip:
            candidates.append(env_ip)

        try:
            hostname = socket.gethostname()
            candidates.extend(socket.gethostbyname_ex(hostname)[2])
        except OSError:
            pass

        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                candidates.append(s.getsockname()[0])
        except OSError:
            pass

        usable = []
        for candidate in dict.fromkeys(candidates):
            try:
                ip = ipaddress.ip_address(candidate)
            except ValueError:
                continue
            if (
                ip.version == 4
                and not ip.is_loopback
                and not ip.is_link_local
                and not ip.is_multicast
                and not ip.is_unspecified
            ):
                usable.append(str(ip))

        def priority(ip_value: str) -> tuple[int, str]:
            if ip_value.startswith("192.168."):
                return (0, ip_value)
            if ip_value.startswith("10."):
                return (1, ip_value)
            parts = ip_value.split(".")
            if len(parts) == 4 and parts[0] == "172" and 16 <= int(parts[1]) <= 31:
                return (2, ip_value)
            if ipaddress.ip_address(ip_value).is_private:
                return (3, ip_value)
            return (4, ip_value)

        if usable:
            return sorted(usable, key=priority)[0]

        return "127.0.0.1"

    @classmethod
    async def register_mdns(cls):
        """
        Register the mDNS service asynchronously.
        """
        local_ip = cls.get_local_ip()
        service_name = f"{cls.instance}.{cls.type_}"
        server_name = "voiceapi.local."

        info = ServiceInfo(
            type_=cls.type_,
            name=service_name,
            addresses=[socket.inet_aton(local_ip)],
            port=cls.port,
            properties={},
            server=server_name
        )

        loop = asyncio.get_running_loop()
        # Run synchronous register_service in executor
        await loop.run_in_executor(None, cls.zeroconf.register_service, info)
        print(f"mDNS registered at {local_ip}:{cls.port} as {server_name}")

    @classmethod
    async def unregister_mdns(cls):
        """
        Unregister all services and close Zeroconf asynchronously.
        """
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, cls.zeroconf.unregister_all_services)
        await loop.run_in_executor(None, cls.zeroconf.close)
        print("mDNS service unregistered and Zeroconf closed")
