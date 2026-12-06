
import sys
from pyln.client import LightningRpc

rpc = LightningRpc(sys.argv[1])


def sats(msat):
    return int(msat) / 1000


info = rpc.getinfo()
channels = rpc.listpeerchannels()["channels"]

print("=== NODE LIGHTNING ===")
print(f"Alias: {info['alias']}")
print(f"Rede: {info['network']}")
print(f"Canais ativos: {info['num_active_channels']}")

total_out = 0
total_in = 0

for channel in channels:

    if channel["state"] != "CHANNELD_NORMAL":
        continue

    if not channel["peer_connected"]:
        continue

    capacity = sats(channel["total_msat"])
    local = sats(channel["to_us_msat"])
    outbound = sats(channel["spendable_msat"])
    inbound = sats(channel["receivable_msat"])

    print()
    print(f"Canal: {channel['short_channel_id']}")
    print(f"Capacidade: {capacity:.3f} sats")
    print(f"Saldo local: {local:.3f} sats")
    print(f"Liquidez de saída: {outbound:.3f} sats")
    print(f"Liquidez de entrada: {inbound:.3f} sats")

    total_out += outbound
    total_in += inbound

print()
print("=== LIQUIDEZ TOTAL ===")
print(f"Outbound: {total_out:.3f} sats")
print(f"Inbound: {total_in:.3f} sats")
