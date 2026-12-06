
import os
from uuid import uuid4
from pyln.client import LightningRpc, RpcError

alice = LightningRpc(os.environ["ALICE_RPC"])
bob = LightningRpc(os.environ["BOB_RPC"])

# Utilizar somente nodes de laboratório.
for node in (alice, bob):
    if node.getinfo()["network"] not in ("regtest", "signet", "testnet", "testnet4"):
        raise SystemExit("Utilize uma rede de testes.")

amount_msat = int(os.environ.get("AMOUNT_MSAT", "1000000"))
if amount_msat <= 0:
    raise SystemExit("Informe um valor positivo.")


print("Pagador:", alice.getinfo()["alias"])
print("Recebedor:", bob.getinfo()["alias"])

# Criar invoice
label = f"aula11-{uuid4().hex[:8]}"

invoice = bob.invoice(
    amount_msat,
    label,
    "Pagamento via Python"
)

bolt11 = invoice["bolt11"]

print("\nInvoice criada:")
print(bolt11)

print("\nPayment hash:")
print(invoice["payment_hash"])

# Consultar estado
def consultar_invoice():
    dados = bob.listinvoices(label)
    return dados["invoices"][0]["status"]


print("\nEstado antes do pagamento:")
print(consultar_invoice())

# Realizar pagamento
print("\nRealizando pagamento...")

try:
    resultado = alice.call("xpay", {
        "invstring": bolt11,
        "maxfee": 1000,
        "retry_for": 5
    })

    print("Pagamento realizado com sucesso!")
    print("Preimage:", resultado["payment_preimage"])

except RpcError as e:
    print("Erro no pagamento:", e.error)

# Confirmar recebimento
print("\nEstado após o pagamento:")
print(consultar_invoice())
