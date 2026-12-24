import os

from ipaddress import ip_network

import uvicorn


def parse_trusted_proxies(value: str) -> list[str]:
    proxies = []

    for item in value.split(","):
        item = item.strip()

        if not item:
            continue

        if item == "*":
            raise ValueError(
                "Trusting all proxies is not permitted"
            )

        network = ip_network(item, strict=True)

        if network.prefixlen == 0:
            raise ValueError(
                "Trusting all IP addresses is not permitted"
            )

        proxies.append(str(network))

    return proxies


def main():
    trusted_proxies = parse_trusted_proxies(
        os.getenv("FORWARDED_ALLOW_IPS", "")
    )

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        proxy_headers=bool(trusted_proxies),
        forwarded_allow_ips=",".join(trusted_proxies),
        access_log=False,
    )


if __name__ == "__main__":
    main()