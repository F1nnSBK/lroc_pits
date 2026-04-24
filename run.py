import os
import rasterio
from rasterio.windows import Window
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import random 
import helper

# --- KONFIGURATION & PFADE ---
DOWNLOAD_DIR = "lroc_images"
DATASET_BASE = "dataset"
POS_DIR = os.path.join(DATASET_BASE, "pits")
NEG_DIR = os.path.join(DATASET_BASE, "negatives")

os.makedirs(DOWNLOAD_DIR, exist_ok=True)
os.makedirs(POS_DIR, exist_ok=True)
os.makedirs(NEG_DIR, exist_ok=True)


# --- FUNKTIONEN ---
def extract_and_save_crop(img_path, center_line, center_sample, save_name_npy, save_name_png, crop_size=256):
    """ Schneidet das Fenster aus und speichert es als Numpy-Array UND als normiertes PNG. """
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

def extract_negatives(img_path, pit_coords, real_name, num_negatives=10, crop_size=256, min_dist=500):
    """ Sucht zufällige Stellen im Bild, die weit genug von Pits entfernt sind. """
    with rasterio.open(img_path) as dataset:
        img_width = dataset.width
        img_height = dataset.height
        
        found = 0
        attempts = 0
        while found < num_negatives and attempts < 100:
            attempts += 1
            rand_line = random.randint(crop_size, img_height - crop_size)
            rand_samp = random.randint(crop_size, img_width - crop_size)
            
            is_safe = True
            for p_line, p_samp in pit_coords:
                dist = np.sqrt((rand_line - p_line)**2 + (rand_samp - p_samp)**2)
                if dist < min_dist:
                    is_safe = False
                    break
            
            if is_safe:
                save_name_npy = os.path.join(NEG_DIR, f"neg_{found}_{real_name}.npy")
                save_name_png = os.path.join(NEG_DIR, f"neg_{found}_{real_name}.png")
                
                extract_and_save_crop(img_path, rand_line, rand_samp, save_name_npy, save_name_png, crop_size)
                found += 1
                
    return found


# --- HAUPT-PIPELINE ---
if __name__ == "__main__":
    df_pits = pd.read_csv("pit_dataset_info.csv")
    grouped_pits = df_pits.groupby('Image_ID')

    print(f"Starte Speicher-optimierte Pipeline für {len(grouped_pits)} Bilder...")

    for image_id, group in grouped_pits:
        # A) DOWNLOAD TRIGGER
        print(f"\n--- Verarbeite {image_id} ---")
        img_url, real_name = helper.get_img_url_via_metadata(image_id)
        
        if not img_url:
            print(f"[-] Überspringe {image_id} (Keine URL gefunden)")
            continue
            
        real_img_path = os.path.join(DOWNLOAD_DIR, f"{real_name}.IMG")
        
        if not os.path.exists(real_img_path):
            print("Lädt herunter...")
            success = helper.download_image(img_url, real_img_path)
        else:
            print("Bild liegt bereits lokal vor.")
            success = True
        
        if success:
            # B.1) SLICE & SAVE POSITIVES
            current_pit_coords = []
            for _, row in group.iterrows():
                pit_name = row['Pit_Name'].replace(" ", "_").replace("/", "-")
                
                save_name_npy = os.path.join(POS_DIR, f"{pit_name}_{real_name}.npy")
                save_name_png = os.path.join(POS_DIR, f"{pit_name}_{real_name}.png")
                
                # Koordinaten für den Negative Miner merken
                line, samp = int(row['Line']), int(row['Sample'])
                current_pit_coords.append((line, samp))
                
                if os.path.exists(save_name_npy) and os.path.exists(save_name_png):
                    print(f"✔ Positiv-Kachel für {pit_name} existiert bereits.")
                    continue
                    
                print(f"Extrahiere Positiv-Kachel für: {pit_name}")
                try:
                    extract_and_save_crop(real_img_path, line, samp, save_name_npy, save_name_png)
                except Exception as e:
                    print(f"[!] Fehler beim Extrahieren von {pit_name}: {e}")
            
            # B.2) SLICE & SAVE NEGATIVES
            print("Suche 10 Negativ-Beispiele...")
            try:
                num_found = extract_negatives(real_img_path, current_pit_coords, real_name)
                print(f"✔ {num_found} Negatives extrahiert.")
            except Exception as e:
                print(f"[!] Fehler beim Negative Mining: {e}")
                
            # C) EAGER DELETION 
            print(f"Lösche riesige Rohdatei: {real_img_path} um Platz zu sparen...")
            try:
                os.remove(real_img_path)
                print("✔ RAM/SSD wieder freigegeben. Bereit für das nächste Bild.")
            except Exception as e:
                print(f"[!] Konnte {real_img_path} nicht löschen: {e}")
            
        else:
            print(f"[!] Fehler beim Download von {image_id}")