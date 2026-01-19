import pyautogui
import time
import pytesseract
import pyperclip
import random
import os
from datetime import datetime
import platform



# ---------- Configuration ----------


#Idées: ouvrire dans un nouvelle onglet pour eviter que le contenue de la page principale change

# Détecter la touche modificateur selon l'OS (ctrl sur Windows/Linux, cmd sur macOS)
MODIFIER_KEY = 'command' if platform.system() == 'Darwin' else 'ctrl'

# Délai aléatoire entre actions (en secondes)
DELAY_MIN = 1.5
DELAY_MAX = 3.5

# Configuration scroll / pagination avec flèche bas
NB_DOWN_PER_ANNONCE = 5.5       # appuis "down" après chaque annonce
PAGE_DOWN_TOTAL_TO_END = 205   # appuis "down" totaux estimés pour atteindre le bas de la page
down_per_annonce = 0
down_total = 0

# Délai plus long après actions lourdes (ex : chargement page)
LONG_DELAY_MIN = 2.5
LONG_DELAY_MAX = 5.0

# Scroll principal entre annonces (pixels)
SCROLL_STEP = 900

# Mots-clés
KEYWORDS = [" eau"," l'eau", " puit", " mare", " forage", " rivière", " ruisseau"," L'EAU", " EAU"," irrigué", " étang", " etang"," d'eau"," D'EAU"]

# Région par défaut si détection automatique échoue (left, top, width, height)
DEFAULT_DESCRIPTION_REGION = (518, 253, 600, 604)

# Position à cliquer pour ouvrir l'annonce (sous la souris)
POS = (1051, 236)

# Fallback si on ne trouve pas de bouton "suivant" (x, y) -> ajustez selon votre page
NEXT_FALLBACK_POS = (1041, 365)

# Paramètres pour la recherche avec scroll du bouton "Voir moins"
SCROLL_SEARCH_MAX_ATTEMPTS = 3
SCROLL_SEARCH_STEP = -100  # negative => scroll down
SCROLL_SEARCH_DELAY = 2

# Dossier pour sauvegarder captures
CAPTURES_DIR = "captures_descriptions"
os.makedirs(CAPTURES_DIR, exist_ok=True)

# Chemin Tesseract
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
# -----------------------------------

# Utilitaires
def rand_sleep(min_s=DELAY_MIN, max_s=DELAY_MAX):
    s = random.uniform(min_s, max_s)
    time.sleep(s)
    return s

def long_rand_sleep():
    return rand_sleep(LONG_DELAY_MIN, LONG_DELAY_MAX)

# Rechercher une image et retourner la box (left, top, width, height)
def trouver_box(image_path, confidence=0.9):
    try:
        box = pyautogui.locateOnScreen(image_path, confidence=confidence)
        if box:
            print(f"[INFO] {image_path} trouvé : {box}")
            return box
        else:
            return None
    except Exception as e:
        print(f"[ERREUR] recherche image {image_path} :", e)
        return None

# Rechercher avec scroll progressif (utile pour 'voir_moins' s'il n'est pas visible)
def trouver_box_with_scrolling(
    image_path,
    confidence=0.9,
    max_attempts=5,
    scroll_amount=-50,             # négatif pour descendre sur la plupart des plateformes
    delay_between_scrolls=0.4,
    grayscale=True,
    region=None                     # ex: (left, top, width, height) pour restreindre la recherche
):
    """
    Cherche image_path sur l'écran. Si non trouvé, scroll puis réessaie jusqu'à max_attempts.
    Si la recherche échoue, la fonction remonte (reverse) autant de fois qu'elle a scrollé.
    - attention au signe de scroll_amount (sur certaines plateformes + remonte, - descend).
    - renvoie la box trouvée ou None/DEFAULT_REGION si non trouvée.
    """
    import time
    import pyautogui

    DEFAULT_REGION = None
    try:
        # 1) Tentative sans scroll
        print(f"[DEBUG] recherche initiale de {image_path} (confidence={confidence}, region={region})")
        try:
            box = pyautogui.locateOnScreen(image_path, confidence=confidence, region=region, grayscale=grayscale)
        except TypeError:
            # certaines versions de pyscreeze/pyautogui n'acceptent pas grayscale param
            box = pyautogui.locateOnScreen(image_path, confidence=confidence, region=region)
        except Exception as e:
            print(f"[WARN] locateOnScreen a levé une exception (initial): {e}")
            box = None

        if box:
            print(f"[INFO] {image_path} trouvé sans scroll : {box}")
            return box

        # 2) Tentatives avec scroll, garder trace du nombre de scrolls effectués
        scrolled_times = 0
        for attempt in range(1, max_attempts + 1):
            print(f"[DEBUG] tentative {attempt}/{max_attempts} : scroll {scroll_amount}")
            try:
                pyautogui.scroll(scroll_amount)
                scrolled_times += 1
            except Exception as e:
                print(f"[WARN] échec du scroll (attempt {attempt}) : {e}")
            time.sleep(delay_between_scrolls)

            try:
                try:
                    box = pyautogui.locateOnScreen(image_path, confidence=confidence, region=region, grayscale=grayscale)
                except TypeError:
                    box = pyautogui.locateOnScreen(image_path, confidence=confidence, region=region)
                except Exception as e:
                    print(f"[WARN] locateOnScreen a levé une exception (attempt {attempt}): {e}")
                    box = None
            except Exception:
                box = None

            if box:
                print(f"[INFO] {image_path} trouvé après {attempt} scroll(s) : {box}")
                return box

        # 3) Si non trouvé après max_attempts -> tenter de revenir en arrière
        print(f"[WARN] {image_path} non trouvé après {max_attempts} scroll(s). Tentative de revenir en arrière ({scrolled_times} scroll(s)).")
        if scrolled_times > 0:
            reverse_amount = -scroll_amount  # inverse du sens initial
            for i in range(scrolled_times):
                try:
                    pyautogui.scroll(reverse_amount)
                except Exception as e:
                    print(f"[WARN] échec du reverse scroll ({i+1}/{scrolled_times}) : {e}")
                time.sleep(delay_between_scrolls)
            print("[INFO] retour en position initiale effectué.")
        else:
            print("[DEBUG] aucun scroll effectué, pas de retour nécessaire.")

        return DEFAULT_REGION
    except Exception as e:
        print(f"[ERREUR] recherche avec scroll de {image_path} : {e}")
        return DEFAULT_REGION

def trouver_bouton_voir_plus():
    return trouver_box('voir_plus.png', confidence=0.9)

def trouver_bouton_voir_moins():
    # d'abord on tente sans scroller
    box = trouver_box('voir_moins.png', confidence=0.9)
    if box:
        return box
    # sinon recherche en scrollant
    return trouver_box_with_scrolling('voir_moins.png', confidence=0.9)

def trouver_description():
    return trouver_box('description.png', confidence=0.9)

def calculer_region_description(
    box_description,
    box_voir_moins,
    padding=(8,8,8,8),
    min_width=600,
    fallback_height=300,
    expand_with_ocr=True,
    max_expand=3,
    expand_pixels_vert=200,
    expand_pixels_horiz=200,
    edge_strip=6,
    white_threshold=250
):
    """
    Retourne (left, top, width, height) couvrant la description.
    - expand_pixels_vert/horiz : pixels à ajouter verticalement/horizontalement par itération.
    - edge_strip : largeur (px) de la bande testée à droite/bas pour détecter du texte collé au bord.
    - white_threshold : seuil pour considérer un pixel comme 'blanc' (0-255).
    """
    import pyautogui
    from PIL import Image, ImageOps
    try:
        import pytesseract
    except Exception:
        pytesseract = None

    screen_w, screen_h = pyautogui.size()
    if not box_description:
        return None

    pad_left, pad_top, pad_right, pad_bottom = padding
    desc_left, desc_top, desc_w, desc_h = box_description
    desc_bottom = desc_top + desc_h

    # top de la région : juste sous le bloc 'Description'
    region_top = desc_bottom + pad_top

    # calcul bottom en fonction de la présence de 'Voir moins'
    if box_voir_moins:
        vm_left, vm_top, vm_w, vm_h = box_voir_moins
        if vm_top > desc_bottom + desc_h * 0.2:
            region_bottom = vm_top - pad_bottom
        else:
            region_bottom = desc_bottom + max(desc_h * 6, vm_h * 4, fallback_height)
    else:
        region_bottom = desc_bottom + max(desc_h * 8, fallback_height)

    # largeur initiale (englobe desc et éventuellement voir_moins)
    if box_voir_moins:
        ext_left = min(desc_left, vm_left)
        ext_right = max(desc_left + desc_w, vm_left + vm_w)
    else:
        ext_left = desc_left
        ext_right = desc_left + max(desc_w, min_width)

    region_left = max(0, ext_left - pad_left)
    region_right = min(screen_w, ext_right + pad_right)

    # garantir largeur minimale
    width = int(region_right - region_left)
    if width < min_width:
        needed = min_width - width
        extra_right = min(needed, screen_w - region_right)
        region_right += extra_right
        needed -= extra_right
        region_left = max(0, region_left - needed)
        width = int(region_right - region_left)

    # clamp top/bottom
    top = max(0, int(region_top))
    bottom = int(min(screen_h, region_bottom))
    if bottom <= top:
        bottom = min(screen_h, top + fallback_height)

    left = int(region_left)
    width = int(region_right - region_left)
    height = max(1, bottom - top)

    # utilitaires OCR / détection bord
    def ocr_suggests_tronque_vertical(img):
        if not pytesseract:
            return False
        try:
            text = pytesseract.image_to_string(img, lang='fra')
        except Exception:
            return False
        s = text.strip()
        if not s:
            return True
        if s.endswith('...') or s.endswith('…') or s.endswith('-'):
            return True
        last = s.splitlines()[-1].strip() if s.splitlines() else ''
        if last and last[-1] not in '.!?;:':
            last_tok = last.split()[-1] if last.split() else ''
            if len(last_tok) <= 4:
                return True
        return False

    def image_has_content_on_right(img, strip_w=edge_strip, thresh=white_threshold):
        # vérifie si la bande de largeur strip_w à l'extrême droite contient du contenu non-blanc
        w, h = img.size
        if w <= strip_w:
            box = (0, 0, w, h)
        else:
            box = (w - strip_w, 0, w, h)
        band = img.crop(box).convert('L')  # niveau de gris
        # getbbox après seuil simple : on considère pixel non-blanc s'il < thresh
        # créer image binaire : pixel 255 si < thresh (présence), sinon 0
        bw = band.point(lambda p: 255 if p < thresh else 0)
        return bw.getbbox() is not None

    def image_has_content_on_bottom(img, strip_h=edge_strip, thresh=white_threshold):
        w, h = img.size
        if h <= strip_h:
            box = (0, 0, w, h)
        else:
            box = (0, h - strip_h, w, h)
        band = img.crop(box).convert('L')
        bw = band.point(lambda p: 255 if p < thresh else 0)
        return bw.getbbox() is not None

    # itérativement, tester et étendre horizontalement ou verticalement si besoin
    attempts = 0
    cur_left, cur_top, cur_width, cur_height = left, top, width, height
    while attempts < max_expand:
        attempts += 1
        try:
            img = pyautogui.screenshot(region=(cur_left, cur_top, cur_width, cur_height))
        except Exception:
            # fallback : image blanche (ne déclenchera pas extension par bord contenu)
            img = Image.new('RGB', (cur_width, cur_height), (255,255,255))

        expand_horiz = image_has_content_on_right(img)
        expand_vert = False
        if expand_with_ocr and pytesseract:
            try:
                expand_vert = ocr_suggests_tronque_vertical(img)
            except Exception:
                expand_vert = False
        else:
            # fallback : détecter si le texte touche le bas de l'image par analyse de bande
            expand_vert = image_has_content_on_bottom(img)

        if not expand_horiz and not expand_vert:
            break

        # appliquer expansions
        if expand_horiz:
            # agrandir vers la droite si possible, sinon réduire left pour élargir
            new_right = min(screen_w, cur_left + cur_width + expand_pixels_horiz)
            added = new_right - (cur_left + cur_width)
            if added == 0:
                # pas d'espace à droite, essayer à gauche (déplacer left vers la gauche)
                new_left = max(0, cur_left - expand_pixels_horiz)
                added_left = cur_left - new_left
                cur_left = new_left
                cur_width = cur_width + added_left
            else:
                cur_width = cur_width + added

        if expand_vert:
            new_bottom = min(screen_h, cur_top + cur_height + expand_pixels_vert)
            added_v = new_bottom - (cur_top + cur_height)
            if added_v == 0:
                # plus d'espace vers le bas -> essayer vers le haut si possible (non souhaité souvent)
                new_top = max(0, cur_top - expand_pixels_vert)
                added_top = cur_top - new_top
                cur_top = new_top
                cur_height = cur_height + added_top
            else:
                cur_height = cur_height + added_v

        # garantir largeur minimale après modifications
        if cur_width < min_width:
            need = min_width - cur_width
            extra_right = min(need, screen_w - (cur_left + cur_width))
            cur_width += extra_right
            need -= extra_right
            cur_left = max(0, cur_left - need) if need > 0 else cur_left

        # protéger boucles infinies : si on a atteint bord écran et rien de modifié, sortir
        if (cur_left == 0 or cur_left + cur_width == screen_w) and (cur_top == 0 or cur_top + cur_height == screen_h):
            break

    # final clamps
    cur_left = int(max(0, min(cur_left, screen_w - 1)))
    cur_top = int(max(0, min(cur_top, screen_h - 1)))
    cur_width = int(max(1, min(cur_width, screen_w - cur_left)))
    cur_height = int(max(1, min(cur_height, screen_h - cur_top)))

    if cur_width <= 0 or cur_height <= 0:
        return None

    return (cur_left, cur_top, cur_width, cur_height)

def extract_text_from_region(region):
    if not region:
        return ""
    try:
        screenshot = pyautogui.screenshot(region=region)
        text = pytesseract.image_to_string(screenshot, lang='fra')
        return text.lower()
    except Exception as e:
        print("[ERREUR] OCR :", e)
        return ""

def is_annonce_valid(description):
    # Mots requis (doivent être présents)
    mots_requis = [" eau"," l'eau", " puit", " mare", " forage", " rivière", " ruisseau"," L'EAU", " EAU"," irrigué", " étang", " etang"," d'eau"," D'EAU"]
    
    # Mots à exclure (doivent être absents)
    mots_exclus = ["zone naturelle", "protégé", "réserve", "zn"]
    
    # Vérifier si tous les mots requis sont présents
    tous_mots_requis_presents = all(
        mot.lower() in description.lower() 
        for mot in mots_requis)
 # Vérifier si aucun mot exclu n'est présent
    aucun_mot_exclu_present = not any(
        mot.lower() in description.lower() 
        for mot in mots_exclus
    )
    
    # L'annonce est valide si tous les mots requis sont présents 
    # ET aucun mot exclu n'est présent
    return tous_mots_requis_presents and aucun_mot_exclu_present
    
def get_current_url():
    try:
        pyautogui.hotkey('ctrl', 'l')
        time.sleep(0.4)
        pyautogui.hotkey('ctrl', 'c')
        time.sleep(0.4)
        pyautogui.press('esc')
        time.sleep(0.2)
        return pyperclip.paste()
    except Exception as e:
        print("[ERREUR] récupération URL :", e)
        return ""

def save_region_screenshot(region, prefix="desc"):
    left, top, width, height = region
    try:
        im = pyautogui.screenshot(region=region)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{prefix}_{timestamp}.png"
        filepath = os.path.join(CAPTURES_DIR, filename)
        im.save(filepath)
        print(f"[SAVE] capture enregistrée : {filepath}")
        return filepath
    except Exception as e:
        print("[ERREUR] sauvegarde capture :", e)
        return None

# Pagination automatique : chercher image 'next' et cliquer, sinon fallback (clic coord ou PageDown)
def go_to_next_page(max_attempts=3):
    try:
        box = trouver_box('NEXT_BUTTON_IMAGES.png', confidence=0.9)
        if box:
            cx = box[0] + box[2] // 2
            cy = box[1] + box[3] // 2
            pyautogui.moveTo(cx, cy)
            rand_sleep()
            pyautogui.click()
            print(f"[PAGINATION] cliqué")
            long_rand_sleep()
            return True
    except Exception as e:
        print("[ERREUR] pagination :", e)
        return False
# Script principal
print("Démarrage dans 5 secondes....")
time.sleep(5)

try:
    pyautogui.scroll(-1000)
    while True:
        # 1. Ouvrir l'annonce dans UN NOUVEL onglet (MODIFIER_KEY + click)
        pyautogui.moveTo(POS[0], POS[1])
        rand_sleep()

        # Maintenir la touche modificateur et cliquer pour ouvrir dans un nouvel onglet
        pyautogui.keyDown(MODIFIER_KEY)
        pyautogui.click()
        pyautogui.keyUp(MODIFIER_KEY)
        print(f"[ACTION] ouverture annonce dans un nouvel onglet (via {MODIFIER_KEY}+click)")
        long_rand_sleep()

        # 1.1 Bascule vers le nouvel onglet (Ctrl+Tab) pour y accéder
        # Note : on utilise Ctrl+Tab pour changer d'onglet — si votre navigateur nécessite une autre combinaison, dites-le.
        pyautogui.hotkey('ctrl', 'tab')
        long_rand_sleep()

        # 2. Scroller pour s'assurer que la description apparaît
        pyautogui.scroll(-SCROLL_STEP)
        rand_sleep()

        # 3. Cliquer "Voir plus" si présent
        voir_plus_box = trouver_box('voir_plus.png', confidence=0.9)
        if voir_plus_box:
            cx = voir_plus_box[0] + voir_plus_box[2] // 2
            cy = voir_plus_box[1] + voir_plus_box[3] // 2
            pyautogui.moveTo(cx, cy)
            rand_sleep()
            pyautogui.click()
            print("[ACTION] clique 'Voir plus'")
            long_rand_sleep()

        # 4. Détecter description & voir_moins
        box_description = trouver_description()
        box_voir_moins = trouver_bouton_voir_moins()
        region = calculer_region_description(box_description, box_voir_moins)
        if region:
            print(f"[INFO] région utilisée pour OCR : {region}")
        else:
            region = DEFAULT_DESCRIPTION_REGION
            print(f"[INFO] région par default pour OCR")

        # 5. Sauvegarder capture de la description
        capture_path = save_region_screenshot(region, prefix="description")

        # 6. OCR et analyse
        description_text = extract_text_from_region(region)
        short = (description_text[:200] + '...') if len(description_text) > 200 else description_text
        print("[OCR] extrait :", short)

        if is_annonce_valid(description_text):
            print("✅ Annonce valide trouvée !")
            url = get_current_url()
            with open("annonces_valides.txt", "a", encoding="utf-8") as f:
                f.write(f"{url} \n")
        else:
            print("Annonce non pertinente.")

        # 7. Fermer l'onglet courant (MODIFIER_KEY + w) pour revenir à l'onglet liste
        pyautogui.hotkey(MODIFIER_KEY, 'w')
        rand_sleep()
        print("[ACTION] onglet fermé, retour à la liste")

        # 8. Pagination automatique :
        paged = False

        for _ in range(NB_DOWN_PER_ANNONCE):
            pyautogui.press('down')
            down_per_annonce += 1
            down_total += 1
            time.sleep(0.3)
            print(f"[INFO] appuyé sur 'down' (sur annonce: {down_per_annonce}/{NB_DOWN_PER_ANNONCE}) - total: {down_total}/{PAGE_DOWN_TOTAL_TO_END}")

            # Si on a atteint le total prévu pour la page -> tenter pagination
            if down_total >= PAGE_DOWN_TOTAL_TO_END:
                print(f"[INFO] atteint {down_total} appuis 'down' -> tentative pagination")
                pyautogui.moveTo(POS[946], POS[957])
                rand_sleep()
                pyautogui.click()
                # Réinitialiser compteurs après tentative de pagination
                down_total = 0
                down_per_annonce = 0

                break  # sortir de la boucle des appuis

        # Si la pagination n'a pas été déclenchée (down_total < PAGE_DOWN_TOTAL_TO_END),
        # on réinitialise le compteur par-annonce pour la prochaine annonce traitée.
        if not paged:
            down_per_annonce = 0

except KeyboardInterrupt:
    print("Script arrêté par l'utilisateur.")