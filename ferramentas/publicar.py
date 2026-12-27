#!/usr/bin/env python3
"""Põe uma app na loja (ou actualiza-a).

    python3 ferramentas/publicar.py Telawvisor-android.apk --novidades "Abre mais depressa"

Lê do próprio APK a versão, a chave e os aparelhos compatíveis, copia-o para apps/ e actualiza
catalogo.json. Falta depois só o commit e o push.
Precisa do Android build-tools (aapt2, apksigner) no PATH.
Uma app nova tem de ser primeiro acrescentada a catalogo.json com id, nome, frase, descricao e icone.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys

REPO = "bwemau/loja-apps"
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOGO = os.path.join(RAIZ, "catalogo.json")


def correr(*c, **k):
    r = subprocess.run(c, capture_output=True, text=True, **k)
    if r.returncode:
        sys.exit(f"Falhou: {' '.join(c)}\n{r.stdout}\n{r.stderr}")
    return r.stdout


p = argparse.ArgumentParser()
p.add_argument("apk")
p.add_argument("--novidades", default="")
a = p.parse_args()

info = correr("aapt2", "dump", "badging", a.apk)
id_, codigo, versao = re.search(r"package: name='(.+?)' versionCode='(\d+)' versionName='(.+?)'", info).groups()
codigo = int(codigo)
min_sdk = int(re.search(r"^(?:sdkVersion|minSdkVersion):'(\d+)'", info, re.M).group(1))
nativos = re.search(r"^native-code: (.+)$", info, re.M)
abis = re.findall(r"'(.+?)'", nativos.group(1)) if nativos else []
chaves = re.findall(r"certificate SHA-256 digest: (\w+)", correr("apksigner", "verify", "--print-certs", a.apk))
if len(chaves) != 1:
    sys.exit(f"Esperava uma só assinatura, encontrei {len(chaves)}")

with open(CATALOGO, encoding="utf-8") as f:
    catalogo = json.load(f)
app = next((x for x in catalogo["apps"] if x["id"] == id_), None)
if app is None:
    sys.exit(f"{id_} não está em catalogo.json; acrescenta primeiro id, nome, frase, descricao e icone")
if app.get("certificado", chaves[0]) != chaves[0]:
    sys.exit("Este APK foi assinado com outra chave: quem já tem a app não o conseguiria instalar")
if app.get("codigo", 0) >= codigo:
    sys.exit(f"A loja já tem a versão {app['versao']} ({app['codigo']}); esta é a {versao} ({codigo})")

if os.path.getsize(a.apk) > 99_000_000:
    sys.exit("O GitHub não aceita ficheiros acima de 100 MB")

pasta = os.path.join(RAIZ, "apps")
os.makedirs(pasta, exist_ok=True)
for velho in os.listdir(pasta):
    if velho.startswith(app["nome"] + "-"):
        os.remove(os.path.join(pasta, velho))
nome = f"{app['nome']}-{versao}.apk"
shutil.copyfile(a.apk, os.path.join(pasta, nome))
if id_ == "ao.luis.lawja":  # Cópia com nome fixo, para o endereço de instalação do README não mudar.
    shutil.copyfile(a.apk, os.path.join(pasta, "Lawja.apk"))

with open(a.apk, "rb") as f:
    dados = f.read()
app.update(
    novidades=a.novidades, versao=versao, codigo=codigo, minSdk=min_sdk, abis=abis,
    tamanho=len(dados), sha256=hashlib.sha256(dados).hexdigest(), certificado=chaves[0],
    apk=f"https://raw.githubusercontent.com/{REPO}/main/apps/{nome}")
with open(CATALOGO, "w", encoding="utf-8") as f:
    json.dump(catalogo, f, ensure_ascii=False, indent=2)
    f.write("\n")
print(f"{app['nome']} {versao} preparada. Falta: git commit e push")
