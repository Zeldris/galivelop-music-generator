"""Tiempos de la apertura de Tarkor (P-hfva98, GVMG-94), en segundos desde su principio: los comparten la tormenta y la música.

Los da vídeo en el hilo (2026-12-31) en segundos de la pieza entera de P-nqezbg, donde la apertura empieza en el 24. Los de la voz son definitivos; la caída
y el grito son topes hasta que lleguen el clip y la grabación. Aquí no hay ni una frase del guion: el repo es público.
"""
STARTS_AT = 24.0                                    # segundo de la pieza entera
SECONDS = 36.6                                      # la escena 5 empieza justo después
# Párrafo: (entra, acaba) de su WAV.
VOICE = {1: (1.5, 5.3), 2: (7.0, 13.7), 3: (21.5, 28.1), 4: (29.0, 35.1)}
CALM = (4.5, 5.1)                                   # el nombre del clan: ahí afloja la tormenta
VOICE_STOPS = 13.5                                  # la voz calla antes de que acabe el WAV del párrafo 2
FALL = (13.8, 15.6)                                 # cae de rodillas
SCREAM = (16.0, 18.4)
ECHO_END = 21.0
# Imagen: segundo en que entra.
IMAGES = {"hondonada": 0.0, "nino": 7.0, "hoy": 21.5}
