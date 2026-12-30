#!/bin/bash
# Downloads the source laws from EUR-Lex into data/laws and checks each file. Usage: bash scripts/get_laws.sh
# Source: (c) European Union, https://eur-lex.europa.eu
cd "$(dirname "$0")/.." || exit 1
mkdir -p data/laws
agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15"
site=https://eur-lex.europa.eu/eli/reg
missing=0

good() { # file, smallest size in bytes, words that must appear in it (skipped for PDF)
  [ -f "$1" ] && [ "$(wc -c < "$1")" -ge "$2" ] || return 1
  case "$1" in *.pdf) head -c 5 "$1" | grep -q "%PDF" ;; *) grep -qi "$3" "$1" ;; esac
}

get() { # name, EUR-Lex path, document number for the data service, smallest size, words
  local out="data/laws/$1" type="application/xhtml+xml" language=eng
  case "$1" in *_de.*) language=deu ;; esac
  case "$1" in *.pdf) type="application/pdf" ;; esac
  good "$out" "$4" "$5" && { echo "ok       $1"; return; }
  curl -sL --compressed -m 90 -A "$agent" -o "$out" "$site/$2"
  if ! good "$out" "$4" "$5" && [ -n "$3" ]; then
    curl -sL --compressed -m 90 -H "Accept: $type" -H "Accept-Language: $language" -o "$out" \
      "http://publications.europa.eu/resource/celex/$3"
  fi
  if good "$out" "$4" "$5"; then echo "ok       $1"; else
    rm -f "$out"; missing=1
    echo "BLOCKED  $1   open in your browser: $site/$2"
  fi
}

get cra.html             2024/2847/oj/eng                         32024R2847 200000 "products with digital elements"
get cra_fix_2025_07.html 2024/2847/corrigendum/2025-07-02/oj/eng  ""         2000   "2024/2847"
get cra_fix_2025_10.html 2024/2847/corrigendum/2025-10-17/oj/eng  ""         2000   "2024/2847"
get r155.pdf             2025/5/oj/eng/pdf                        42025X0005 100000 ""
get r156.html            2021/388/oj/eng                          42021X0388 50000  "software update"

# German versions: same articles and paragraph numbers. A correction can exist in one language only.
get cra_de.html             2024/2847/oj/deu                         32024R2847 200000 "Produkte mit digitalen Elementen"
get cra_fix_2024_12_de.html 2024/2847/corrigendum/2024-12-05/oj/deu  "32024R2847R%2801%29" 1500 "2024/2847"
get cra_fix_2025_07_de.html 2024/2847/corrigendum/2025-07-02/oj/deu  "32024R2847R%2802%29" 1500 "2024/2847"
get cra_fix_2025_10_de.html 2024/2847/corrigendum/2025-10-17/oj/deu  "32024R2847R%2803%29" 1500 "2024/2847"
get r155_de.html            2025/5/oj/deu                            42025X0005 50000  "Cybersicherheit"
get r156_de.html            2021/388/oj/deu                          42021X0388 50000  "Softwareaktualisierung"
[ $missing = 0 ] && echo "All files are here." || echo "Some files are missing, see the lines that say BLOCKED."
