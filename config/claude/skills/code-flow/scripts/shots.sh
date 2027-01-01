#!/bin/bash
# Look at a built page: bash shots.sh page.html out-dir
# Saves the top, each case in parts, expanded code, footer and phone screenshots, and prints what to check.
set -euo pipefail
page=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
mkdir -p "$2"; out=$(cd "$2" && pwd)
ab() { agent-browser --session "code-flow-$$" "$@" 2>/dev/null; }
trap 'ab close >/dev/null || true' EXIT
theme() { ab eval "document.documentElement.dataset.theme='$1'" >/dev/null; }
width() { ab eval "'$1: page is '+document.documentElement.scrollWidth+'px in a '+innerWidth+'px window'"; }

ab open "file://$page" >/dev/null || { echo "cannot start the browser: run this outside the sandbox, and check that agent-browser is installed" >&2; exit 1; }
ab set viewport 1200 1000 >/dev/null
ab wait 1000 >/dev/null
theme light
width desktop
ab screenshot "$out/1-top-light.png" >/dev/null
n=$(ab eval "document.querySelectorAll('#cases button').length")
for ((i = 0; i < n; i++)); do
  ab eval "document.querySelectorAll('#cases button')[$i].click(); scrollTo(0,0); 'case $i: '+document.querySelectorAll('#flow .off').length+' rows do not run, undefined in the text: '+[...document.querySelectorAll('h1,h3,p,.map,#cases,.name')].some(e=>{const c=e.cloneNode(true);c.querySelectorAll('code').forEach(x=>x.remove());return /undefined|NaN/.test(c.textContent)})"
  # In slices, because one full-page picture is too tall to read.
  ab set viewport 1200 2400 >/dev/null
  tall=$(ab eval "document.documentElement.scrollHeight")
  for ((y = 0, s = 1; y < tall; y += 2400, s++)); do
    ab eval "scrollTo(0,$y)" >/dev/null
    ab screenshot "$out/2-case-$i-part-$s.png" >/dev/null
  done
  ab set viewport 1200 1000 >/dev/null
done
theme dark
ab eval "document.getElementById('all').click(); document.querySelector('#flow .node').scrollIntoView()" >/dev/null
ab wait 300 >/dev/null
ab eval "'open blocks: '+document.querySelectorAll('#flow details[open]').length+' of '+document.querySelectorAll('#flow details').length"
ab screenshot "$out/3-expanded-dark.png" >/dev/null
ab eval "document.getElementById('all').click(); document.querySelector('footer').scrollIntoView()" >/dev/null
ab screenshot "$out/4-footer-dark.png" >/dev/null
ab set viewport 390 844 >/dev/null
width phone
ab eval "[...document.querySelectorAll('#flow .node')].sort((a,b)=>b.style.getPropertyValue('--d')-a.style.getPropertyValue('--d'))[0].scrollIntoView()" >/dev/null
ab screenshot "$out/5-phone-deepest.png" >/dev/null
echo "screenshots: $out"
