import os
import rasterio
from rasterio.windows import Window
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import helper

def extract_and_save_crop(img_path, center_line, center_sample, save_name_npy, save_name_png, crop_size=256):
    """ Schneidet das Fenster aus und speichert es als numpy array UND als normiertes PNG. """
    half = crop_size // 2
    row_off = (center_line - 1) - half
    col_off = (center_sample - 1) - half
    
    with rasterio.open(img_path) as dataset:
        window = Window(col_off, row_off, crop_size, crop_size)
        crop = dataset.read(1, window=window)
        
    np.save(save_name_npy, crop)
    
    vmin, vmax = np.percentile(crop, (2, 98))
    
    if vmax > vmin:
        crop_normalized = np.clip((crop - vmin) / (vmax - vmin), 0, 1)
    else:
        crop_normalized = crop
        
    plt.imsave(save_name_png, crop_normalized, cmap='gray')
    
    return True

df_pits = pd.read_csv("pit_dataset_info.csv")

grouped_pits = df_pits.groupby('Image_ID')

download_dir = "lroc_images"
dataset_dir = "dataset/pits"
os.makedirs(download_dir, exist_ok=True)
os.makedirs(dataset_dir, exist_ok=True)

print(f"Starte Speicher-optimierte Pipeline für {len(grouped_pits)} Bilder...")

for image_id, group in grouped_pits:
    img_path = os.path.join(download_dir, f"{image_id}.IMG")
    
    # A) DOWNLOAD TRIGGER
    print(f"\n--- Verarbeite {image_id} ---")
    img_url, real_name = helper.get_img_url_via_metadata(image_id)
    
    if not img_url:
        print(f"[-] Überspringe {image_id} (Keine URL)")
        continue
        
    real_img_path = os.path.join(download_dir, f"{real_name}.IMG")
    
    if not os.path.exists(real_img_path):
        print("Lädt herunter...")
        success = helper.download_image(img_url, real_img_path)
    else:
        print("Bild liegt bereits lokal vor.")
        success = True
    
    if success:
        # B) SLICE & SAVE 
        for _, row in group.iterrows():
            pit_name = row['Pit_Name'].replace(" ", "_").replace("/", "-")
            
            save_name_npy = os.path.join(dataset_dir, f"{pit_name}_{real_name}.npy")
            save_name_png = os.path.join(dataset_dir, f"{pit_name}_{real_name}.png")
            
            if os.path.exists(save_name_npy) and os.path.exists(save_name_png):
                print(f"✔ Kachel für {pit_name} existiert bereits.")
                continue
                
            print(f"Extrahiere Kachel für: {pit_name}")
            try:
                extract_and_save_crop(
                    img_path=real_img_path, 
                    center_line=int(row['Line']), 
                    center_sample=int(row['Sample']), 
                    save_name_npy=save_name_npy,
                    save_name_png=save_name_png
                )
            except Exception as e:
                print(f"[!] Fehler beim Extrahieren von {pit_name}: {e}")
            
        # C) EAGER DELETION 
        print(f"Lösche riesige Rohdatei: {real_img_path} um Platz zu sparen...")
        try:
            os.remove(real_img_path)
            print("✔ RAM/SSD wieder freigegeben. Bereit für das nächste Bild.")
        except Exception as e:
            print(f"[!] Konnte {real_img_path} nicht löschen: {e}")
        
    else:
        print(f"[!] Fehler beim Download von {image_id}")