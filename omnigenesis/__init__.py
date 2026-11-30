"""OmniGénesis: simulador universal de evolución y civilizaciones.

El paquete se divide en capas que solo dependen hacia abajo:

- ``nucleo``: dominio y simulación. No importa interfaz ni audio.
- ``audio``: voz por lector de pantalla, mezclador, síntesis y narrador.
- ``servicios``: actualizador, componentes descargables y gestor de mods.
- ``interfaz``: ventanas wxPython accesibles.
- ``editor``: editor accesible de mods y escenarios.
"""
