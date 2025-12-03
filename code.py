import json
import datetime
import time
import requests
import wikipedia
import random
from qgis.core import QgsLayoutItemPicture, QgsLayoutSize, QgsLayoutPoint, QgsUnitTypes, QgsLayoutItemLabel, QgsProject, QgsPointXY
from PyQt5.QtGui import QFont, QColor
from qgis.core import (QgsPalLayerSettings, QgsTextFormat, QgsVectorLayerSimpleLabeling, QgsTextBufferSettings, QgsProject)
import unicodedata

# forcer le formatage en UTF-8
def to_ascii_utf8(text):
    """Convertit un texte en UTF-8 en supprimant les caractères spéciaux."""
    if text is None:
        return ""

    # Normalisation unicode → décomposition des accents
    text = unicodedata.normalize('NFKD', text)

    # Suppression des accents et caractères non ASCII
    text = text.encode('ascii', 'ignore').decode('ascii')

    # Toujours renvoyer une chaîne UTF-8 propre
    return text

# Main path
monCheminDeBase = r'C:/Users/e-dmartins/Documents/DM_programmation_niveau_avance'

date = datetime.date.today()
aujourdhui_en = str(date)
aujourdhui_fr = date.strftime("%d/%m/%Y")

project = QgsProject.instance() #donne accès à tout ce qui concerne le projet QGIS (cocuhes, chemin du fichier, mise en page...)
manager = project.layoutManager() # outil qui permet de manipuler toutes les mises en page du projet QGIS

# Définition de la projetion de notre projet afin de ne pas avoir de bug lors de l'import des couches
project = QgsProject.instance()
...
crs = QgsCoordinateReferenceSystem.fromEpsgId(4326)
project.setCrs(crs)
project.setEllipsoid('EPSG:4326')

# Permet d'importer la couche OSM au projet QGIS
urlWithParams = "type=xyz&url=http://tile.openstreetmap.org/{z}/{x}/{y}.png" # source du raster
osm = QgsRasterLayer(urlWithParams, "OpenStreetMap", "wms") # chargement de la couche dans QGIS

# Chemin vers mes couches
gares = QgsVectorLayer(monCheminDeBase + '/Donnees_brutes/gares-de-voyageurs.shp', 'gares', 'ogr') # chemin de la couche + nom de la couche + provider pour lire la couche
Bretagne = QgsVectorLayer (monCheminDeBase + '/Donnees_brutes/Bretagne.shp', 'Bretagne', 'ogr')
communes = QgsVectorLayer (monCheminDeBase + '/Donnees_brutes/communes.shp', 'communes', 'ogr')
troncons_voies_ferrees = QgsVectorLayer(monCheminDeBase + '/Donnees_brutes/troncons_voies_ferrees.shp', 'troncons_voies_ferrees', 'ogr')

# Ouverture des couches dans le projet QGIS
project.addMapLayer(osm)
project.addMapLayer(Bretagne)
project.addMapLayer(communes)
project.addMapLayer(troncons_voies_ferrees)
project.addMapLayer(gares)

# modification de la transparence OSM 
osm.setOpacity(0.75)

# Rafraichissement du canevas de la carte QGIS (actualisation du SCR, transparence..)
iface.mapCanvas().refresh()

# Créer une nouvelle couche des gares en prenant que celles qui sont en Bretagne
gares_bretagne_path = monCheminDeBase + r'/Donnees_traitees/gares_bretagne.shp'

processing.run('qgis:intersection', {
    "INPUT": gares,              # ma couche des gares (champ de localisation)ma couche représentant la Bretagne (champ qui va être intersecté par le champs de localisation)
    "OVERLAY": Bretagne,           # ma couche des gares (champ de localisation)
    "INPUT_FIELDS": ["Nom", "Trigramme", "Segments_DR", "Code_commun", "Codes_UIC"],  # liste des noms de champs de la couche input, pour quels attributs de la couche principale on veut garder
    "OVERLAY_FIELDS": ["fid", "cleabs", "nom_offici", "nom_offi_1", "code_insee", "code_siren"],   # liste des noms de champs de la couche overlay, pour quels attributs de la couche secondaire on veut garder
    "OVERLAY_FIELDS_PREFIX": "",
    "OUTPUT": gares_bretagne_path # nom du fichier en sortie
})

# Ouverture de la nouvelle couche au projet
gares_bretagne = QgsVectorLayer(gares_bretagne_path, "gares_bretagne", "ogr") 
project.addMapLayer(gares_bretagne)

# ajout du champ "Nom_gare" à ma couche "gares_bretagne"
# Récupérer la couche active
layer = iface.activeLayer()

# Vérifier si la couche est valide
if not layer:
    print("Aucune couche active trouvée.")
else:
    
# Démarrer l'édition
    layer.startEditing()

# Ajouter un nouveau champ 'Nom_gare' si il n'existe pas déjà
if 'Nom_gare' not in [field.name() for field in layer.fields()]:
    from qgis.PyQt.QtCore import QVariant
    layer.dataProvider().addAttributes([QgsField('Nom_gare', QVariant.String)])
    layer.updateFields()

# Remplir le champ 'Nom_gare' avec "Gare de " + valeur du champ 'Nom'
nom_idx = layer.fields().indexFromName('Nom')
nom_gare_idx = layer.fields().indexFromName('Nom_gare')

for feature in layer.getFeatures():
    nom_commune = feature['Nom']
    feature[nom_gare_idx] = f"Gare de {nom_commune}"
    layer.updateFeature(feature)

# Sauvegarder les modifications
layer.commitChanges()
print("Le champ 'Nom_gare' a été créé et rempli avec succès !")

# Register layer
mes_gares_bretagne = project.mapLayersByName("gares_bretagne")[0]

# Copier la couche gares bretagne
gare_bretagne_unique = mes_gares_bretagne.clone()
gare_bretagne_unique.setName('Pour sélection')
project.addMapLayer(gare_bretagne_unique)

# Remove layers
project.removeMapLayer(gares)

# Symbologie simple de la couche troncons_voies_ferrees
# Créer un symbole pour les voies ferrées
symbole_rail = QgsLineSymbol.createSimple({
    'line_style': 'dash',    # style en tirets
    'line_width': '0.7',     # largeur de trait légèrement plus épaisse
    'color': 'brown'         # couleur marron pour les rails
})

# Appliquer le symbole à la couche voies ferrées
troncons_voies_ferrees.renderer().setSymbol(symbole_rail)

# Raffraichit le rendu de la couche
troncons_voies_ferrees.triggerRepaint()

# Met à jour le panneau des couches
iface.layerTreeView().refreshLayerSymbology(troncons_voies_ferrees.id())

# Symbologie simple de la couche communes
# Créer un symbole de remplissage pour la couche communes
symbole_communes = QgsFillSymbol.createSimple({
    'color': '255,200,150,100',   # orange clair
    'outline_color': '0,0,0',     # contour noir
    'outline_width': '0.3',       # largeur du contour (plutot fine)
    'style': 'solid'              # style de remplissage (plein)
})

# Appliquer le symbole à la couche communes
communes.renderer().setSymbol(symbole_communes)

# Raffraichit le rendu de la couche
communes.triggerRepaint()

# Met à jour le panneau des couches
iface.layerTreeView().refreshLayerSymbology(communes.id())

# Symbologie simple de la couche gares_bretagne
# Créer un symbole simple pour les gares_bretagne
symbole_gares_bretagne = QgsMarkerSymbol.createSimple({
    'color': '0,0,255',        # bleu
    'size': '3',               # taille du symbole
    'outline_color': '0,0,0',  # contour noir
    'outline_width': '0.5'     # largeur du contour
})

# Appliquer le symbole à la couche gares_bretagne
gares_bretagne.renderer().setSymbol(symbole_gares_bretagne)

# Raffraîchir le rendu de la couche
gares_bretagne.triggerRepaint()

# Mettre à jour le panneau des couches
iface.layerTreeView().refreshLayerSymbology(gares_bretagne.id())

# Symbologie simple de la couche Bretagne
# Créer un symbole de remplissage pour le département Bretagne
symbole_bretagne = QgsFillSymbol.createSimple({
    'color': '150,200,255,100',   # bleu clair semi-transparent
    'outline_color': '0,0,0',     # contour noir
    'outline_width': '0.5',       # contour un peu plus marqué
    'style': 'solid'               # remplissage plein
})

# Appliquer le symbole à la couche Bretagne
Bretagne.renderer().setSymbol(symbole_bretagne)

# Raffraîchir le rendu de la couche
Bretagne.triggerRepaint()

# Mettre à jour le panneau des couches
iface.layerTreeView().refreshLayerSymbology(Bretagne.id())

# Récupérer la couche Communes 
layers = QgsProject.instance().mapLayersByName("communes") 
if not layers: 
    raise Exception("La couche 'communes' n'a pas été trouvée.") 
communes = layers[0]
    
# Préparer les paramètres de labels 
label_settings = QgsPalLayerSettings() 
label_settings.fieldName = "nom_offici" # adapte si le nom de champ est différent (ex: "Nom" ou '"NOM"') 
label_settings.enabled = True

# Placement autour du point (pour que les labels bougent au zoom/déplacement) 
# Utilise AroundPoint si disponible, sinon tombe sur OverPoint 
if hasattr(QgsPalLayerSettings, "AroundPoint"): 
    label_settings.placement = QgsPalLayerSettings.AroundPoint 
else: 
    label_settings.placement = QgsPalLayerSettings.OverPoint
    
# Format du texte : Arial Black 8pt 
text_format = QgsTextFormat() 
font = QFont("Arial Black") 
font.setPointSize(8) 
text_format.setFont(font) 
text_format.setSize(8) 
text_format.setColor(QColor(0, 0, 0))

# Buffer (halo) blanc pour lisibilité
buffer = QgsTextBufferSettings()
buffer.setEnabled(True)
buffer.setSize(0.8)               # épaisseur du halo en mm (ajuste si besoin)
buffer.setColor(QColor(255, 255, 255))
text_format.setBuffer(buffer)

label_settings.setFormat(text_format)
 
# Petite distance entre le symbole et le label (en mm)
try:
    label_settings.dist = 1.0
except Exception:
    # certaines versions utilisent un autre mécanisme ; on ignore si absent
    pass
 
# Essayer d'activer l'évitement de chevauchement si l'API le permet (optionnel)
try:
    # Certaines versions ont l'attribut 'placementFlags' et la constante 'AllowOverlapOff'
    if hasattr(QgsPalLayerSettings, "AllowOverlapOff"):
        label_settings.placementFlags = QgsPalLayerSettings.AllowOverlapOff
except Exception:
    # si non disponible, on continue sans lever d'erreur
    pass
 
# Appliquer le labeling
labeling = QgsVectorLayerSimpleLabeling(label_settings)
communes.setLabeling(labeling)
communes.setLabelsEnabled(True)
 
# Forcer le rafraîchissement
communes.triggerRepaint()
iface.layerTreeView().refreshLayerSymbology(communes.id())

# zoom sur les gares_bretagnes
extent_mes_gares_bretagne = mes_gares_bretagne.extent()
iface.mapCanvas().setExtent(extent_mes_gares_bretagne)
iface.mapCanvas().refresh()
time.sleep(0.5)

# ON DÉMARRE LA BOUCLE
Liste_gares_bretagne = list(mes_gares_bretagne.getFeatures()) # on récupère les entités des gares et on convertit le générateur en liste pour y accéder facilement
for feat in Liste_gares_bretagne[:15]: # on parcours seulement les 15 premières entités
    
# On récupère les attributs de l'entité
    gares_bretagne_name = feat['Nom_gare']    # récupère le nom de la gare depuis le champs nom_gare
    communes_bretagne_name = feat['Nom']    # récupère le nom de la commune depuis le champs nom
    id_gares_bretagne = feat['Code_commu'] # récupère l'identifiant associé à la gare
    layoutName = str(gares_bretagne_name)    # crée une chaine de caractère avec le nom de la gare (peut servir plus tard pour le titre des cartes)
    layoutName_2 = str(communes_bretagne_name)  
    
    expr_filtre = u"Code_commu = '{}'".format(id_gares_bretagne) # on construit une expression de filtre pour sélectionner uniquement l'entité avec son ID
    gare_bretagne_unique.setSubsetString(expr_filtre) # applique le filtre à la couhe
    gare_bretagne_unique.setName(layoutName) # on renomme la couche avec le nom du sommet
    
    # Symbole simple gares bretagne :
    symbole_gare_bretagne_unique = QgsMarkerSymbol.createSimple({'name': 'Cercle', 'color': '0,0,255', 'outline_color': 'black', 'size': '7'})
    gare_bretagne_unique.renderer().setSymbol(symbole_gare_bretagne_unique)
    gare_bretagne_unique.triggerRepaint()
    
    iface.layerTreeView().refreshLayerSymbology(gare_bretagne_unique.id())
    iface.mapCanvas().refresh()
    
    # Filter sur les autres gares
    expr_exclusion = u"OSM_ID <> '{}'".format(id_gares_bretagne)
    mes_gares_bretagne.setSubsetString(expr_exclusion)
    
    # Rename the peaks layer
    mes_gares_bretagne.setName('Autres gares')
    
    # Peaks Symbology
    symbol_mes_gares_bretagne = QgsMarkerSymbol.createSimple({'name': 'Cercle', 'color': 'purple', 'outline_color': 'black', 'size': '5'})
    mes_gares_bretagne.renderer().setSymbol(symbol_mes_gares_bretagne)
    mes_gares_bretagne.triggerRepaint()

    iface.layerTreeView().refreshLayerSymbology(mes_gares_bretagne.id())
    iface.mapCanvas().refresh()
    
    # Wikipédia
    try: # bloc d'essai, Python va tenter d'exécuter le code à l'intérieur de ce bloc. Si ça ne fonctionne pas, ça ira directement au bloc except
        resume_wiki = wikipedia.summary(layoutName, sentences=3) # Utilise le module python pour récupérer un résumé d'article +titre de l'article wikipédia à chercher + limite du résumé
    except: # si on erreur survient (exemple : article inexistant), python éxécute le bloc suivant
        resume_wiki = "" # résumé wiki comme chaîne vide si la récupération du résumé échoue
        
    # Vérification de la non-existence d'une mise en page de même nom
    # Suppression de la mise en page si il existe (éviter les doublons ou erreur de création)
    layouts_list = manager.printLayouts() # outil qui gère les layouts du projet (liste des layouts existants et créés)
    for layout in layouts_list: # on parcourt chaque layout existant dans le projet
        if layout.name() == layoutName: # comparaison des layouts pour voir s'ils ont le même nom
            manager.removeLayout(layout) # supprime le layout existant si ils ont le même nom
            
    # Créer un nouveau layout de carte vide
    layout = QgsPrintLayout(project) # création d'un layout vide associé au projet
    layout.initializeDefaults() # initialise le layout avec les paramètres par défaut (taille, orientation marge...)
    layout.setName(layoutName) # Donne un nom spécifique au layout
    manager.addLayout(layout) # ajoute le layout créé au projet
    
    # Charger une carte vide
    layout_map = QgsLayoutItemMap(layout) # créé l'élément carte associé au layout
    layout_map.setRect(20, 20, 100, 100)    # définit la taille initiale et la position de la carte dans le layout

    # Zoom sur les gares de bretagne sur le canva
    extent = gare_bretagne_unique.extent()
    iface.mapCanvas().setExtent(extent)
    iface.mapCanvas().zoomScale(20000)
    iface.mapCanvas().refresh()
    
    # Zoom sur les gares de bretagne sur le layout
    layout_map.setExtent(iface.mapCanvas().extent())
    layout_map.setScale(100000)
     
    # Ajout de l'élément au layout
    layout.addLayoutItem(layout_map)
    
    # Redimensionner la carte
    layout_map.attemptMove(QgsLayoutPoint(5, 27, QgsUnitTypes.LayoutMillimeters)) # déplace le coin supérieur gauche de la carte à 5 mm à droite et 27 mm vers le bas du layout
    layout_map.attemptResize(QgsLayoutSize(220, 178, QgsUnitTypes.LayoutMillimeters)) # redimensionne la carte à 220 x 178 mm
    layout_map.setFrameEnabled(True) # active un cadre visible autour de la carte
    
    # Légende personnalisée
    tree_layers = project.layerTreeRoot().children() # récupération des couches telles qu'elles apparaissent sur QGIS
    checked_layers = [layer.name() for layer in tree_layers if layer.isVisible()] # Vérifie si la couche est cochée comme visible dans QGIS
    print(f"Je vais ajouter uniquement {checked_layers} à la légende." )
     
    layers_to_remove = [layer for layer in project.mapLayers().values() if layer.name() not in checked_layers] # permet d'afficher seulement les couches visibles dans la légende
    print(f"Je vais retirer {layers_to_remove} de la légende." )
     
    legend = QgsLayoutItemLegend(layout) # créé un nouvel élément "légende" pour la mise en page
    legend.setTitle("Légende") # ajoute un titre en haut de la légende
     
    layout.addLayoutItem(legend) # ajoute l'élément légénde dans la mise en page
     
    legend.attemptMove(QgsLayoutPoint(240, 24, QgsUnitTypes.LayoutMillimeters)) # place la légende dans la page selon les coordonnées (x = 240 mm, y = 24 mm)
    
    # Cette ligne permettra de ne pas sortir les couches inutilisées de votre panneau des calques QGIS, mais uniquement de la légende
    legend.setAutoUpdateModel(False) # la légende de la mise en page ne doit plus se mettre à jour automatiquement
     
    m = legend.model() # accès aux couches visibles de la légende
    g = m.rootGroup() # accès à la structure originale de la légende
    for l in layers_to_remove: # contient les couches qui ne doivent pas apparaitre dans la légende
        g.removeLayer(l) # les retire uniquement dans la légende, pas dans le projet
     
    legend.adjustBoxSize() # recalcule la taille de la légende, ajuste automatiquement le cadre afin de le mettre dans les bonnes dimensions
    
    # --- Récupération de l'image Wikipédia ---
    wiki_api_url = "https://fr.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "titles": layoutName,
        "prop": "images",
        "format": "json"
    }

    try:
        response = requests.get(wiki_api_url, params=params)
        data = response.json()

        pages = data['query']['pages']
        page = next(iter(pages.values()))

        image_name = None
        if 'images' in page:
            for img in page['images']:
                name = img['title']
                if name.lower().endswith(('.jpg', '.jpeg', '.png')):
                    image_name = name
                    break

        if image_name:
            image_url = f"https://commons.wikimedia.org/wiki/Special:FilePath/{image_name.replace(' ', '_')}"
        else:
            image_url = ''

    except Exception as e:
        print(f"Erreur API Wikipédia pour {layoutName} :", e)
        image_url = ''

    # --- Ajout de l'image dans le layout ---
    if image_url != '':
        layout_map = QgsLayoutItemPicture(layout)
        layout_map.setPicturePath(image_url)
        layout.addLayoutItem(layout_map)
        layout_map.attemptResize(QgsLayoutSize(75, 75, QgsUnitTypes.LayoutMillimeters))
        layout_map.attemptMove(QgsLayoutPoint(9, 31, QgsUnitTypes.LayoutMillimeters))
    else:
        print(f"Aucune image trouvée pour {layoutName}")
        
    # Titre
    title = QgsLayoutItemLabel(layout) # on crée un élément de texte dans la mise en page
    title.setText(layoutName) # le texte du titre sera le contenu de layoutName = le nom de la gare
    title.setFont(QFont("Calibri", 40)) # Le texte sera affiché en Calibri, taille 40
    title.adjustSizeToText() # QGIS adapte automatiquement la taille de l'élément au texte
    layout.addLayoutItem(title) # le titre est visible dans la mise en page
    title.attemptMove(QgsLayoutPoint(5, 4, QgsUnitTypes.LayoutMillimeters)) # déplace le titre à la position x = 5 et y = 4
    title.attemptResize(QgsLayoutSize(180, 30, QgsUnitTypes.LayoutMillimeters)) # on redimensionne le texte pour faire largeur : 180 mm et hauteur : 30 mm
    
    # Création du sous-titre
    subtitle = QgsLayoutItemLabel(layout)  # pareil que le titre
    subtitle.setText(f"commune de {layoutName_2}") # nom de la commune en sous-titre
    subtitle.setFont(QFont("Calibri", 20))  # pareil que le titre
    subtitle.setFontColor(QColor(6, 77, 114)) # couleur de police
    subtitle.adjustSizeToText()  # pareil que le titre
    layout.addLayoutItem(subtitle)  # pareil que le titre
    subtitle.attemptMove(QgsLayoutPoint(5, 19, QgsUnitTypes.LayoutMillimeters))  # pareil que le titre
    
    # Définir une police
    myMetaFont = QFont("Arial", 10)   # nom de la police, taille en points
    myMetaFont.setBold(True)          # optionnel : mettre en gras

    # --- Copyright ---
    # Dans QGIS, si tu utilises un fond OSM (XYZ Tiles), il n'y a pas d'attribut "copyright".
    # On ajoute donc directement la mention standard :
    mesCopyright = "© OpenStreetMap contributors"

    # --- OSM User ---
    # Si tu as importé un fichier OSM en vecteur (points, lignes, polygones),
    # tu peux essayer de récupérer l'attribut 'user' (créateur de l'objet).
    # Sinon, on met une valeur par défaut.
    monUser = ''
    layers = QgsProject.instance().mapLayersByName("nom_de_ta_couche")  # remplace par le vrai nom
    if layers:
        layer = layers[0]
        if isinstance(layer, QgsVectorLayer):
            # Vérifier si le champ 'user' existe
            if 'user' in [f.name() for f in layer.fields()]:
                for feat in layer.getFeatures():
                    monUser = feat['user']
                    print("Utilisateur OSM :", monUser)
                    break
            else:
                monUser = "inconnu"
        else:
            # Cas raster : pas d'attributs
            monUser = ""
    else:
        monUser = "inconnu"

    # --- Meta 1 ---
    # On crée un label qui combine le copyright et l'utilisateur
    meta1 = QgsLayoutItemLabel(layout)
    meta1.setText(mesCopyright + ' (' + monUser + ')')
    meta1.setFont(myMetaFont)
    meta1.adjustSizeToText()
    layout.addLayoutItem(meta1)
    meta1.attemptMove(QgsLayoutPoint(20, 196, QgsUnitTypes.LayoutMillimeters))
    meta1.attemptResize(QgsLayoutSize(204, 8, QgsUnitTypes.LayoutMillimeters))
    meta1.setHAlign(Qt.AlignRight)

    # --- Meta 2 ---
    # Un deuxième label avec un message personnalisé et la version de QGIS
    meta2 = QgsLayoutItemLabel(layout)
    meta2.setText("BD TOPO IGN, SNCF. Carte générée le "
                  + aujourdhui_fr + " avec QGIS " + Qgis.QGIS_VERSION)
    meta2.setFont(myMetaFont)
    meta2.adjustSizeToText()
    layout.addLayoutItem(meta2)
    meta2.attemptMove(QgsLayoutPoint(20, 200, QgsUnitTypes.LayoutMillimeters))
    meta2.attemptResize(QgsLayoutSize(204, 8, QgsUnitTypes.LayoutMillimeters))
    meta2.setHAlign(Qt.AlignRight)

   # Échelle
    scalebar = QgsLayoutItemScaleBar(layout) # on crée l'objet échelle dans le layout
    scalebar.setStyle('Line Ticks Up') # style graphique de l'échelle
    scalebar.setUnits(QgsUnitTypes.DistanceKilometers) # unité de distance (km)
    scalebar.setNumberOfSegments(2) # nombre de segments à droite
    scalebar.setNumberOfSegmentsLeft(0) # nombre de segments à gauche
    scalebar.setUnitsPerSegment(1) # longueur d'un segment
    scalebar.setLinkedMap(layout_map) # lier l'échelle à la carte
    scalebar.setUnitLabel('km') # libellé de l'unité
    scalebar.setFont(QFont('Calibri', 20)) # police d'écriture pour les chiffres et labels
    scalebar.update() # mise à jour de l'échelle
     
    layout.addLayoutItem(scalebar) # ajouter l'échelle au layout
    scalebar.update() # s'assurer que l'échelle a bien été appelée
     
    scalebar.attemptMove(QgsLayoutPoint(10, 185, QgsUnitTypes.LayoutMillimeters)) # position de l'échelle graphique x = 10 mm depuis la gauche et y = 185 mm depuis le haut
    
    # Logo
    Logo = QgsLayoutItemPicture(layout) # création de l'objet image dans le layout
    Logo.setPicturePath("https://www.roudour.bzh/wp-content/uploads/2021/02/1200px-Region-bretagne-logo.svg.png") # définition du chemin de l'image
     
    layout.addLayoutItem(Logo) # ajout de l'image au layout
     
    Logo.attemptResize(QgsLayoutSize(60, 15, QgsUnitTypes.LayoutMillimeters)) # redimensionner le logo (largeur : 60 mm et hauteur : 15 mm)
    Logo.attemptMove(QgsLayoutPoint(240,3, QgsUnitTypes.LayoutMillimeters))
    
    # Logo 2
    Logo_2 = QgsLayoutItemPicture(layout)
    Logo_2.setPicturePath("https://www.actuia.com/storage/uploads/2020/09/logo20CY20UCP202.png")
     
    layout.addLayoutItem(Logo_2)
     
    Logo_2.attemptResize(QgsLayoutSize(60, 15, QgsUnitTypes.LayoutMillimeters))
    Logo_2.attemptMove(QgsLayoutPoint(260,3, QgsUnitTypes.LayoutMillimeters))
    
        # Wikipedia summary
    myWikiContent = ''
    try:
        wikipedia.set_lang("fr")
        myWikiContent = wikipedia.summary(layoutName, sentences=3)

        myWikiContent = myWikiContent.replace('== Géographie ==', '').replace('\n\n', '\n')
        myWikiContent = myWikiContent.replace('== Description ==', '').replace('\n\n', '\n')
        myWikiContent = myWikiContent.replace('== Toponymie ==', '').replace('\n\n', '\n')
        myWikiContent = myWikiContent.replace('== Notes et références ==', '').replace('\n\n', '\n')
        myWikiContent = myWikiContent.replace('== Annexes ==', '').replace('\n\n', '\n')
        
        myWikiContent = myWikiContent.replace('=== Situation ===', '').replace('\n\n', '\n')
        myWikiContent = myWikiContent.replace('=== Bibliographie ===', '').replace('\n\n', '\n')
        
        myWikiContent = myWikiContent.replace('\n\n', '\n')

        print(str(myWikiContent).replace("'", ''))

        # Check the relevance of the result
        if layoutName.lower() in str(myWikiContent).lower() or 'gares' in str(myWikiContent).lower():
            None
        else:
            myWikiContent = ''

    except Exception:
        print('Problème Wikipédia !')
        pass

    # Texte
    myBoldFont = QFont("Arial", 12)  # police Arial, taille 12
    myBoldFont.setBold(True)          # mettre en gras

    if myWikiContent != '':
        TextCustom = QgsLayoutItemLabel(layout)
        TextCustom.setText("Wikipédia :")
        TextCustom.setFont(myBoldFont)
        layout.addLayoutItem(TextCustom)
        TextCustom.attemptMove(QgsLayoutPoint(230, 90, QgsUnitTypes.LayoutMillimeters))
        TextCustom.attemptResize(QgsLayoutSize(60, 100, QgsUnitTypes.LayoutMillimeters))

        TextCustom = QgsLayoutItemLabel(layout)
        TextCustom.setText(myWikiContent)
        TextCustom.setFont(QFont('Verdana', 11))
        layout.addLayoutItem(TextCustom)
        TextCustom.attemptMove(QgsLayoutPoint(230, 95, QgsUnitTypes.LayoutMillimeters))
        TextCustom.attemptResize(QgsLayoutSize(60, 100, QgsUnitTypes.LayoutMillimeters))

    if myWikiContent == '':
        TextCustom = QgsLayoutItemLabel(layout)
        TextCustom.setText('Euuuuh...')
        TextCustom.setFont(QFont('Verdana', 11))
        layout.addLayoutItem(TextCustom)
        TextCustom.attemptMove(QgsLayoutPoint(230, 90, QgsUnitTypes.LayoutMillimeters))
        TextCustom.attemptResize(QgsLayoutSize(60, 100, QgsUnitTypes.LayoutMillimeters))
        
    # récupérer le segment de fréquentation de la gare
    segment_frequentation = feat['Segments_D']  # 'A', 'B' ou 'C'

    # Ajouter le segment au titre
    layout_title_text = f"{layoutName} ({segment_frequentation})"
    title.setText(layout_title_text)

    # Ajouter une légende explicative
    legend_segments = QgsLayoutItemLabel(layout)
    legend_segments.setText("Segments de fréquentation :\nA = Très fréquenté\nB = Moyennement fréquenté\nC = Peu fréquenté")
    legend_segments.setFont(QFont("Arial", 10))
    layout.addLayoutItem(legend_segments)
    legend_segments.attemptMove(QgsLayoutPoint(180, 5, QgsUnitTypes.LayoutMillimeters))
    legend_segments.adjustSizeToText()
    
    # Export PDF
    manager = QgsProject.instance().layoutManager() # récupère le gestionnaire de mises en page du projet
    layout = manager.layoutByName(layoutName) # récupère une mise en page par son nom
    exporter = QgsLayoutExporter(layout) # permet d'exporter un layout dans différents formats
    exporter.exportToPdf("C:/Users/e-dmartins/Documents/DM_programmation_niveau_avance_cartes" + layoutName + ".pdf",QgsLayoutExporter.PdfExportSettings()) # export en PDF + chemin en sortie
  




