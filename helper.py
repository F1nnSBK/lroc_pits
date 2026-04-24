import requests
import xmltodict
import pandas as pd
import os


BASE_URL = "https://oderest.rsl.wustl.edu/live2/"


def fetch_lroc_metadata(query_params):
    """
    Sendet eine Anfrage an die NASA ODE API und gibt die Daten als Dictionary zurück.
    """
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/xml",
    }
    
    try:
        print(f"Starte Abfrage für: {query_params.get('westernlongitude') or query_params.get('productid')}...")
        
        response = requests.get(BASE_URL, headers=headers, params=query_params, verify=False)
        
        if response.status_code == 200:
            data_dict = xmltodict.parse(response.text)
            
            if 'Status' in data_dict.get('ODE', {}) and data_dict['ODE']['Status'] == 'ERROR':
                print("NASA-Server meldet Logik-Fehler:", data_dict['ODE'].get('Error'))
                return None
                
            print("DURCHBRUCH! Metadaten erfolgreich empfangen.")
            return data_dict
        else:
            print(f"Fehler: Status Code {response.status_code}")
            return None
            
    except Exception as e:
        print(f"Netzwerk-Fehler: {e}")
        return None
    

def get_download_urls(product_id):
    """
    Holt die direkten URLs für .IMG und .LBL Dateien basierend auf einer Product ID.
    """
    params = {
        "query": "product",
        "results": "f",
        "ihid": "LRO",
        "iid": "LROC",
        "productid": product_id
    }
    
    data = fetch_lroc_metadata(params)
    files = []
    if data and 'ODE' in data and 'Products' in data['ODE']:
        product = data['ODE']['Products']['Product']
        file_list = product.get('Product_Files', {}).get('Product_File', [])
        for f in file_list:
            files.append({
                'URL': f['URL'],
                'Type': f['Type'],
                'FileName': f['FileName']
            })
    return files