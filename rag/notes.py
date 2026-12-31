"""This project's own words beside paragraphs that name other laws only by number. Based on CRA Recitals 25 to 27
and on the titles of the laws they name.

The page shows them under the paragraph. The search and the language model get them too, marked as notes: without them
nothing in Article 2(2) says that it is about cars.
"""

NOTES = {
    "CRA Article 2(2)": "In plain words: (a) and (b) are medical devices, (c) is motor vehicles such as cars",
    "CRA Article 2(3)": "In plain words: aviation products certified under EU aviation safety rules",
    "CRA Artikel 2 Absatz 2": (
        "Zur Einordnung: Die Buchstaben a und b betreffen Medizinprodukte, "
        "Buchstabe c betrifft Kraftfahrzeuge, etwa Autos."
    ),
    "CRA Artikel 2 Absatz 3": (
        "Zur Einordnung: Betroffen sind Luftfahrtprodukte, "
        "die nach den EU-Vorschriften für die Zivilluftfahrt zertifiziert sind."
    ),
    "CRA Article 2(4)": "In plain words: marine equipment",
    "CRA Artikel 2 Absatz 4": "Zur Einordnung: Betroffen ist Schiffsausrüstung.",
    # The Commission used this power in Delegated Regulation (EU) 2025/1535 of 29 July 2025, Article 1.
    "CRA Article 2(5)": (
        "Used since: Delegated Regulation (EU) 2025/1535 excludes motorcycles and similar vehicles, except cycles "
        "designed to pedal"
    ),
    "CRA Artikel 2 Absatz 5": (
        "Bereits angewandt: Die Delegierte Verordnung (EU) 2025/1535 nimmt Krafträder und ähnliche Fahrzeuge aus, "
        "nicht aber Fahrzeuge der Klasse L1e, die für den Pedalantrieb ausgelegt sind."
    ),
}
