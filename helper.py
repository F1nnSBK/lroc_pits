import requests
import xmltodict
import os
import re
import urllib3
from tqdm import tqdm

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://oderest.rsl.wustl.edu/live2/"

def get_img_url_via_metadata(product_id):
    params = {
        "query": "product",
        "results": "m",
        "ihid": "LRO",
        "iid": "LROC",
        "productid": f"*{product_id}*" 
    }
    
    try:
        response = requests.get(BASE_URL, params=params, verify=False, timeout=15)
        
        print(f"\n--- NASA API RESPONSE LOG FÜR {product_id} ---")
        print(f"Status Code: {response.status_code}")
        print(f"Raw XML (erste 500 Zeichen):\n{response.text[:500]}")
        print("--------------------------------------------------")
        
        if response.status_code != 200:
            return None, None
            
        data = xmltodict.parse(response.text)
        
        if 'ODEResults' in data and 'Products' in data['ODEResults'] and data['ODEResults']['Products']:
            product = data['ODEResults']['Products']['Product']
            
            if isinstance(product, list):
                product = product[0]
            
            label_url = product.get('LabelURL')
            if label_url:
                img_url = re.sub(r"\.(xml|lbl)$", ".IMG", label_url, flags=re.IGNORECASE)
                product_name = product.get('Product_name', product_id)
                
                print(f"✔ Treffer für {product_id} -> {product_name}")
                return img_url, product_name
                
    except Exception as e:
        print(f"API Fehler bei {product_id}: {e}")
        
    return None, None

def download_image(url, save_path):
    if not save_path.upper().endswith(".IMG"):
        save_path = save_path + ".IMG"

    save_path = save_path.replace(".IMG.IMG", ".IMG")
    try:
        response = requests.get(url, stream=True, verify=False)
        total_size = int(response.headers.get('content-length', 0))
        with open(save_path, "wb") as f, tqdm(
            desc=os.path.basename(save_path),
            total=total_size,
            unit='iB',
            unit_scale=True,
            unit_divisor=1024,
        ) as bar:
            for data in response.iter_content(chunk_size=1024):
                size = f.write(data)
                bar.update(size)
        return True
    except Exception as e:
        print(f"Fehler beim Download: {e}")
        return False