import os
import sys
import time
import json
import re
import csv
from bs4 import BeautifulSoup
from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select

def configurar_navegador():
    return Driver(uc=True, window_size="1920,1080", headless=False)

def resolver_cloudflare_general(driver):
    try:
        cf_iframes = driver.find_elements(By.XPATH, "//iframe[contains(@src, 'cloudflare') or contains(@title, 'Widget')]")
        if cf_iframes:
            print("   [!] Resolviendo Cloudflare...")
            driver.switch_to.frame(cf_iframes[0])
            checkbox = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, "//input[@type='checkbox'] | //label[@class='ctp-checkbox-label']"))
            )
            time.sleep(1)
            checkbox.click()
            time.sleep(10)
            driver.switch_to.parent_frame()
            return True
    except Exception:
        pass
    return False

def seleccionar_region():
    regiones = {
        "1": ("Amazonas", "amazonas"),
        "2": ("Loreto", "loreto"),
        "3": ("Madre de Dios", "madre-de-dios"), # Corregido para formato URL
        "4": ("Ancash", "ancash"),
        "5": ("Apurimac", "apurimac"),
        "6": ("Arequipa", "arequipa"),
        "7": ("Ayacucho", "ayacucho"),
        "8": ("Cajamarca", "cajamarca"),
        "9": ("Cusco", "cusco"),
        "10": ("Huancavelica", "huancavelica"),
        "11": ("Huanuco", "huanuco"),
        "12": ("Ica", "ica"),
        "13": ("Junin", "junin"),
        "14": ("La Libertad", "la-libertad"),
        "15": ("Lambayeque", "lambayeque"),
        "16": ("Lima/Callao", "lima"),
        "17": ("Moquegua", "moquegua"),
        "18": ("Pasco", "pasco"),
        "19": ("Piura", "piura"),
        "20": ("Puno", "puno"),
        "21": ("San Martin", "san-martin"),
        "22": ("Tacna", "tacna"),
        "23": ("Tumbes", "tumbes"),
        "24": ("Ucayali", "ucayali")
    }
    
    print("\n" + "="*40)
    print("   EXTRACTOR DE DATOS SENAMHI")
    print("="*40)
    print("Selecciona la región a descargar:\n")
    for key, val in regiones.items():
        print(f"  {key}. {val[0]}")
    print("\n" + "-"*40)
    
    while True:
        opcion = input("Ingresa el número de tu opción (1-24): ").strip()
        if opcion in regiones:
            return regiones[opcion]
        print("[!] Opción inválida. Por favor, ingresa un número del 1 al 23.")

def main():
    nombre_departamento, parametro_url = seleccionar_region()
    url_mapa_senamhi = f'https://www.senamhi.gob.pe/mapas/mapa-estaciones-2/?dp={parametro_url}'

    carpeta_base = nombre_departamento.title()
    os.makedirs(carpeta_base, exist_ok=True)

    print(f"\n=== INICIANDO EXTRACCIÓN MASIVA: {nombre_departamento.upper()} ===")
    
    driver = configurar_navegador()

    try:
        print("[*] Cargando el mapa...")
        driver.get(url_mapa_senamhi)
        time.sleep(4)
        resolver_cloudflare_general(driver)
        time.sleep(2)

        html_fuente = driver.page_source
        soup = BeautifulSoup(html_fuente, 'html.parser')
        
        script_objetivo = None
        for script in soup.find_all('script'):
            if script.string and 'var PruebaTest =' in script.string:
                script_objetivo = script.string
                break

        if not script_objetivo:
            print("[-] Error: No se pudo cargar el JS de las estaciones.")
            return

        match = re.search(r"var PruebaTest\s*=\s*(\[.*?\])\s*;", script_objetivo, re.DOTALL)
        if not match:
            print("[-] Error: No se encontró la lista de estaciones.")
            return

        json_bruto = match.group(1)
        estaciones = []
        
        for bloque in re.finditer(r'\{([^{}]+)\}', json_bruto):
            texto_bloque = bloque.group(0)
            nom_match = re.search(r'"nom"\s*:\s*"([^"]+)"', texto_bloque)
            cod_match = re.search(r'"cod"\s*:\s*"([^"]+)"', texto_bloque)
            cate_match = re.search(r'"cate"\s*:\s*"([^"]+)"', texto_bloque)
            
            if nom_match and cod_match:
                estaciones.append({
                    'nom': nom_match.group(1),
                    'cod': cod_match.group(1),
                    'cate': cate_match.group(1).strip() if cate_match else "SIN_TIPO"
                })

        if not estaciones:
            print("[-] Error: No se pudieron extraer datos de las estaciones.")
            return

        print(f"[+] Se encontraron {len(estaciones)} estaciones. Descargando en la carpeta '{carpeta_base}'...\n")

        for estacion in estaciones:
            nombre = estacion.get('nom').strip()
            codigo = estacion.get('cod')
            categoria = estacion.get('cate')
            
            carpeta_tipo = os.path.join(carpeta_base, categoria)
            nombre_carpeta_seguro = f"{codigo} - {re.sub(r'[\\/*?:\"<>|]', '', nombre)}"
            ruta_carpeta = os.path.join(carpeta_tipo, nombre_carpeta_seguro)
            os.makedirs(ruta_carpeta, exist_ok=True)
            
            print(f"\n-> Procesando: {nombre} (Cod: {codigo} | Tipo: {categoria})")
            
            try:
                # --- NUEVA BÚSQUEDA FLEXIBLE A PRUEBA DE "Ñ" Y TILDES ---
                driver.switch_to.default_content()
                WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.CLASS_NAME, "leaflet-marker-icon")))
                
                marcadores = driver.find_elements(By.CLASS_NAME, "leaflet-marker-icon")
                marcador_objetivo = None
                
                for m in marcadores:
                    titulo = m.get_attribute("title")
                    if titulo:
                        # Comparamos todo en minúsculas estrictas para ignorar el formato del SENAMHI
                        if nombre.lower() in titulo.lower() and categoria.lower() in titulo.lower():
                            marcador_objetivo = m
                            break
                            
                if not marcador_objetivo:
                    raise Exception(f"No se encontró el icono en el mapa para {nombre}")
                    
                driver.execute_script("arguments[0].click();", marcador_objetivo)
                # --------------------------------------------------------
                
                WebDriverWait(driver, 10).until(EC.visibility_of_element_located((By.XPATH, "//iframe[contains(@class, 'iframeLoad')]")))
                
                iframes = driver.find_elements(By.XPATH, "//iframe[contains(@class, 'iframeLoad')]")
                iframe_activo = next((f for f in reversed(iframes) if f.is_displayed()), iframes[-1])
                driver.switch_to.frame(iframe_activo)
                
                time.sleep(2)
                resolver_cloudflare_general(driver)
                
                pestana_tabla = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, "//a[contains(., 'Tabla') or contains(., 'TABLA')]"))
                )
                driver.execute_script("arguments[0].click();", pestana_tabla)
                
                time.sleep(3.5) 
                
                fechas_disponibles = []
                try:
                    elemento_select = driver.find_element(By.ID, "CBOFiltro")
                    selector_fechas = Select(elemento_select)
                    fechas_disponibles = [opt.text.strip() for opt in selector_fechas.options if re.match(r"^\d{4}-\d{2}$", opt.text.strip())]
                except Exception as e:
                    print(f"   [!] No se encontraron meses. Causa: {e}")
                
                if fechas_disponibles:
                    print(f"   [*] Extrayendo {len(fechas_disponibles)} meses...")
                else:
                    print("   [!] La estación no tiene datos disponibles en la tabla o está inactiva.")
                    driver.switch_to.default_content()
                    try:
                        driver.execute_script("arguments[0].click();", driver.find_element(By.CLASS_NAME, "leaflet-popup-close-button"))
                    except: pass
                    time.sleep(1)
                    continue

                for fecha in fechas_disponibles:
                    try:
                        driver.switch_to.default_content()
                        iframes_modal = driver.find_elements(By.XPATH, "//iframe[contains(@class, 'iframeLoad')]")
                        iframe_modal_activo = next((f for f in reversed(iframes_modal) if f.is_displayed()), iframes_modal[-1])
                        driver.switch_to.frame(iframe_modal_activo)

                        try:
                            driver.execute_script("document.getElementById('contenedor').contentDocument.body.innerHTML = '';")
                        except Exception:
                            pass

                        elemento_select = WebDriverWait(driver, 5).until(EC.presence_of_element_located((By.ID, "CBOFiltro")))
                        Select(elemento_select).select_by_visible_text(fecha)
                        
                        iframe_datos = WebDriverWait(driver, 5).until(EC.presence_of_element_located((By.ID, "contenedor")))
                        driver.switch_to.frame(iframe_datos)
                        
                        tablas_validas = []
                        intentos_datos = 0
                        
                        while intentos_datos < 15: 
                            resolver_cloudflare_general(driver)
                            sopa_datos = BeautifulSoup(driver.page_source, 'html.parser')
                            tablas = sopa_datos.find_all('table')
                            
                            if len(tablas) >= 2 and len(tablas[-1].find_all('tr')) > 2:
                                tablas_validas = tablas
                                break
                            
                            time.sleep(0.5) 
                            intentos_datos += 1
                        
                        if tablas_validas:
                            nombre_archivo = f"{codigo}-{fecha}.csv"
                            ruta_archivo = os.path.join(ruta_carpeta, nombre_archivo)
                            
                            with open(ruta_archivo, 'w', newline='', encoding='utf-8') as f:
                                writer = csv.writer(f)
                                writer.writerow([
                                    "Fuente: SENAMHI / DRD * Datos sin control de calidad. * El uso de estos datos será de entera responsabilidad del usuario.",
                                    "Leyenda: * S/D = Sin Datos. * T = Trazas (Precipitación < 0.1 mm/día)."
                                ])
                                
                                for t in tablas_validas:
                                    for fila in t.find_all('tr'):
                                        datos_fila = []
                                        for celda in fila.find_all(['th', 'td']):
                                            texto_celda = celda.text.strip().replace("\n", " ")
                                            if re.match(r"^\d{4}/\d{2}/\d{2}$", texto_celda):
                                                texto_celda = texto_celda.replace("/", "-")
                                            datos_fila.append(texto_celda)
                                            
                                        if any(datos_fila): 
                                            writer.writerow(datos_fila)
                                            
                            print(f"      [OK] Guardado: {nombre_archivo}")
                        else:
                            print(f"      [!] Tabla vacía o tiempo agotado para {fecha}")
                        
                    except Exception as e_fecha:
                        print(f"      [ERROR] Falló {fecha} - Causa: {e_fecha}")

                driver.switch_to.default_content()
                boton_cerrar = WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.CLASS_NAME, "leaflet-popup-close-button")))
                driver.execute_script("arguments[0].click();", boton_cerrar)
                time.sleep(1)
                
            except Exception as e:
                print(f"   [X] Saltando estación. Error: {e}")
                driver.switch_to.default_content() 
                try:
                    boton_cerrar = driver.find_element(By.CLASS_NAME, "leaflet-popup-close-button")
                    driver.execute_script("arguments[0].click();", boton_cerrar)
                except:
                    pass
                time.sleep(1)
                
    except Exception as e:
        print(f"[-] Error crítico en ejecución principal: {e}")
    finally:
        driver.quit()
        print("\n=== PROCESO TERMINADO ===")
        sys.exit(0)

if __name__ == '__main__':
    main()