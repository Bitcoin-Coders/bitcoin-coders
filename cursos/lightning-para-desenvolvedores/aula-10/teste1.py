from pyln.client import LightningRpc
import os
rpc = LightningRpc(os.environ["RPC"])
info = rpc.getinfo()
print("======================")
print (info["alias"])
print("======================")
print(info["id"])
print("======================")
print(info["num_active_channels"])
print("======================")
print(rpc.listpeerchannels())
print("======================")
print(rpc.call("getinfo"))
