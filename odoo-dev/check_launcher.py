import ast
import os
import xml.etree.ElementTree as ET

root = r"C:\odoo-dev\custom-addons\mohammed_home_launcher"

with open(os.path.join(root, "__manifest__.py"), encoding="utf-8-sig") as f:
    manifest = ast.literal_eval(f.read())

print("Manifest: OK")

for name in [
    "static/src/xml/home_launcher.xml",
    "views/home_launcher_menu.xml",
]:
    ET.parse(os.path.join(root, name))
    print(name, ": XML OK")

for asset in manifest["assets"]["web.assets_backend"]:
    path = os.path.join(os.path.dirname(root), asset.replace("/", os.sep))
    print(asset, ":", "OK" if os.path.isfile(path) else "MISSING")

print("Dependencies:", manifest["depends"])