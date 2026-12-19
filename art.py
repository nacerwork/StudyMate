"""Small original inline vector illustrations, embedded locally."""
LOGO = """
<svg width="40" height="40" viewBox="0 0 44 44" aria-hidden="true">
<rect width="44" height="44" rx="13" fill="#6346cf"/>
<path fill="#d5caff" d="M8 14q7-1 13 3v16q-5-4-13-4z"/>
<path fill="white" d="M23 17q6-4 13-3v15q-8 0-13 4z"/>
<path d="M23 5q1 5 6 6-5 1-6 6-1-5-6-6 5-1 6-6Z" fill="#ffe086"/>
</svg>"""
ILLUSTRATION = """
<svg viewBox="0 0 370 192" class="books" aria-hidden="true">
<defs>
 <pattern id="dots" width="6" height="6" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r=".8" fill="#9683df"/></pattern>
 <linearGradient id="book" x2="0.9" y2="1"><stop stop-color="#a493ff"/><stop offset="1" stop-color="#7451dd"/></linearGradient>
</defs>
<ellipse cx="188" cy="167" rx="133" ry="12" fill="#dcd3fa"/>
<circle cx="184" cy="91" r="80" fill="#e3dbff"/>
<circle cx="109" cy="67" r="34" fill="url(#dots)" opacity=".55"/>
<g stroke="#29234b" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round">
 <g transform="rotate(-5 180 133)">
  <path d="M104 128h169q-7 16 0 30H104q-23-14 0-30" fill="#fffaf1"/>
  <path d="M108 130h166v-5H108a18 18 0 0 0 0 36h166v-5H108a13 13 0 0 1 0-26Z" fill="#f29b64"/>
  <path d="M228 142h40m-78 6h77" stroke="#cab39c" stroke-width="1.5"/>
  <path d="M139 140h22l-4 29-9-7-12 7z" fill="#fc9e71"/>
 </g>
 <g transform="rotate(5 180 116)">
  <path fill="#fffaf1" d="M84 98h166l-1 26H84q7-13 0-26z"/>
  <path fill="#66c3b1" d="M82 94h162a17 17 0 0 1 0 34H82v-5h161a12 12 0 0 0 0-24H82z"/>
  <path d="M91 108h70m-70 7h44" stroke="#c6b39f" stroke-width="1.5"/>
  <rect x="203" y="94" width="16" height="34" fill="#66c3b1"/>
 </g>
 <g transform="rotate(-8 182 76)">
  <path d="M101 72l34-25h147l-28 25z" fill="url(#book)"/>
  <path d="M112 74h143q-7 11 0 23H110q-14-16 2-23" fill="#fffbf4"/>
  <path d="M256 70H110a15 15 0 0 0 0 30h146v-5H112a10 10 0 0 1 0-20h144z" fill="#886bea"/>
  <path d="M244 84h-42" stroke="#c6b39f" stroke-width="1.5"/>
  <path fill="#fcd76c" d="M136 69h17v26l-8-6-9 6z"/>
 </g>
 <g transform="rotate(27 205 48)">
  <path d="M164 40h86v14h-86l-21-7z" fill="#ffd26d"/><path d="M165 40l-3 7 3 7-22-7z" fill="#fff0ce"/>
  <path d="M150 45v4l-7-2z" fill="#29234b"/><path d="M244 40h14q8 7 0 14h-14Z" fill="#fa9989"/>
  <path d="M235 40h10v14h-10z" fill="#fffffc"/><path d="M171 47h63" stroke-width="1.4"/>
 </g>
 <path d="M74 32q1 13 13 14-12 1-13 14-2-13-13-14 11-1 13-14z" fill="#ffd26d"/>
 <path d="M302 82q1 10 10 11-9 1-10 11-2-10-10-11 8-1 10-11z" fill="#ffd26d"/>
 <path d="M62 106l-12-4m14 14-14 4m21 4-6 10M274 34l5-9m4 13 12-4" fill="none"/>
</g></svg>"""


def image_tag(svg, attrs):
    from base64 import b64encode
    xml = svg.strip().replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    data = b64encode(xml.encode()).decode()
    return f'<img src="data:image/svg+xml;base64,{data}" alt="" {attrs}>'


LOGO = image_tag(LOGO, 'width="40" height="40"')
ILLUSTRATION = image_tag(ILLUSTRATION, 'class="books"')

CARDS = image_tag("""
<svg viewBox="0 0 245 192">
<g stroke="#262744" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round">
 <ellipse fill="#bde4d7" stroke="none" cx="126" cy="166" rx="99" ry="10"/>
 <circle fill="#caf1e6" stroke="none" cx="127" cy="93" r="80"/>
 <g transform="rotate(14 135 90)">
  <rect x="87" y="26" width="101" height="130" rx="12" fill="#FFC776"/>
  <rect x="91" y="21" width="100" height="130" rx="12" fill="#FFE29C"/>
  <path d="M161 34h16m-8-7v14" stroke-width="3"/>
 </g>
 <g transform="rotate(-11 104 95)">
  <rect x="51" y="31" width="109" height="134" rx="13" fill="#6fc9b3"/>
  <rect x="55" y="26" width="109" height="133" rx="13" fill="#fffef9"/>
  <rect x="67" y="40" width="84" height="64" rx="9" fill="#82dac2"/>
  <path d="M97 62c0-14 24-16 24-1 0 8-12 9-12 17" fill="none" stroke-width="7"/>
  <circle cx="109" cy="91" r="3.4" fill="#262744"/>
  <circle cx="76" cy="120" r="5" fill="#ffd578"/>
  <circle cx="76" cy="139" r="5" fill="#d1c6ff"/>
  <path d="M90 120h51m-51 19h35"/>
 </g>
 <circle cx="166" cy="133" r="28" fill="#4dba9d"/>
 <circle cx="169" cy="129" r="28" fill="#845ff0"/>
 <path d="M156 129l9 9 17-19" fill="none" stroke="white" stroke-width="6"/>
 <path d="M36 54q1 12 12 13-11 1-12 13-1-12-12-13 11-1 12-13Z" fill="#ffd471"/>
 <path d="M207 97l12-4m-9 14 13 4M65 27l-5-11m-4 14-10-5"/>
</g></svg>""", 'class="cards"')
WORLD = image_tag("""
<svg viewBox="0 0 40 40">
 <rect width="40" height="40" rx="13" fill="#f1edff"/>
 <g fill="none" stroke="#6544c9" stroke-width="1.7"><circle cx="20" cy="20" r="11"/>
 <ellipse cx="20" cy="20" rx="5" ry="11"/><path d="M9 20h22"/></g>
</svg>""", 'width="40" height="40"')
