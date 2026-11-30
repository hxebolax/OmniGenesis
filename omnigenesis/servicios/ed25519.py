"""Firma Ed25519 (RFC 8032) con la biblioteca estándar de Python.

El actualizador comprueba con esto que una versión nueva o un componente los ha firmado quien
publica el juego. No depende de ningún paquete externo: el juego compilado no necesita
``cryptography``. Sigue el código de referencia del RFC 8032 y las pruebas lo comprueban con sus
vectores oficiales. Verificar una firma solo maneja datos públicos.
"""

from __future__ import annotations

import hashlib

Punto = tuple[int, int, int, int]

P = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
RAIZ_M1 = pow(2, (P - 1) // 4, P)


def _h(datos: bytes) -> bytes:
	"""SHA-512, la función resumen que fija el estándar."""
	return hashlib.sha512(datos).digest()


def _inv(x: int) -> int:
	"""Inverso modular (pequeño teorema de Fermat)."""
	return pow(x, P - 2, P)


def _suma(a: Punto, b: Punto) -> Punto:
	"""Suma de dos puntos de la curva en coordenadas extendidas."""
	aa = (a[1] - a[0]) * (b[1] - b[0]) % P
	bb = (a[1] + a[0]) * (b[1] + b[0]) % P
	cc = 2 * a[3] * b[3] * D % P
	dd = 2 * a[2] * b[2] % P
	e = bb - aa
	f = dd - cc
	g = dd + cc
	h = bb + aa
	return (e * f % P, g * h % P, f * g % P, e * h % P)


def _por(escalar: int, punto: Punto) -> Punto:
	"""Producto de un escalar por un punto (doblar y sumar)."""
	resultado: Punto = (0, 1, 1, 0)
	while escalar > 0:
		if escalar & 1:
			resultado = _suma(resultado, punto)
		punto = _suma(punto, punto)
		escalar >>= 1
	return resultado


def _iguales(a: Punto, b: Punto) -> bool:
	"""Compara dos puntos sin normalizarlos."""
	return (a[0] * b[2] - b[0] * a[2]) % P == 0 and (a[1] * b[2] - b[1] * a[2]) % P == 0


def _x_de(y: int, signo: int) -> int | None:
	"""Recupera la coordenada x a partir de y y del bit de signo."""
	if y >= P:
		return None
	x2 = (y * y - 1) * _inv(D * y * y + 1) % P
	if x2 == 0:
		return None if signo else 0
	x = pow(x2, (P + 3) // 8, P)
	if (x * x - x2) % P != 0:
		x = x * RAIZ_M1 % P
	if (x * x - x2) % P != 0:
		return None
	if (x & 1) != signo:
		x = P - x
	return x


_GY = 4 * _inv(5) % P
_GX = _x_de(_GY, 0)
assert _GX is not None
G: Punto = (_GX, _GY, 1, _GX * _GY % P)


def _comprimir(punto: Punto) -> bytes:
	"""Punto en sus 32 bytes normalizados."""
	zi = _inv(punto[2])
	x = punto[0] * zi % P
	y = punto[1] * zi % P
	return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _descomprimir(datos: bytes) -> Punto | None:
	"""Punto a partir de sus 32 bytes, o ``None`` si no está en la curva."""
	if len(datos) != 32:
		return None
	y = int.from_bytes(datos, "little")
	signo = y >> 255
	y &= (1 << 255) - 1
	x = _x_de(y, signo)
	if x is None:
		return None
	return (x, y, 1, x * y % P)


def _expandir(semilla: bytes) -> tuple[int, bytes]:
	"""Escalar secreto y prefijo derivados de la semilla privada."""
	if len(semilla) != 32:
		raise ValueError("La clave privada debe tener 32 bytes.")
	h = _h(semilla)
	a = int.from_bytes(h[:32], "little")
	a &= (1 << 254) - 8
	a |= 1 << 254
	return a, h[32:]


def publica(semilla: bytes) -> bytes:
	"""Clave pública (32 bytes) de una clave privada (32 bytes)."""
	a, _prefijo = _expandir(semilla)
	return _comprimir(_por(a, G))


def firmar(semilla: bytes, mensaje: bytes) -> bytes:
	"""Firma (64 bytes) de un mensaje con la clave privada."""
	a, prefijo = _expandir(semilla)
	pub = _comprimir(_por(a, G))
	r = int.from_bytes(_h(prefijo + mensaje), "little") % L
	rs = _comprimir(_por(r, G))
	h = int.from_bytes(_h(rs + pub + mensaje), "little") % L
	return rs + int.to_bytes((r + h * a) % L, 32, "little")


def verificar(pub: bytes, mensaje: bytes, firma: bytes) -> bool:
	"""Verdadero si la firma (64 bytes) de ese mensaje es de la clave pública (32 bytes)."""
	if len(pub) != 32 or len(firma) != 64:
		return False
	a = _descomprimir(pub)
	r = _descomprimir(firma[:32])
	if a is None or r is None:
		return False
	s = int.from_bytes(firma[32:], "little")
	if s >= L:
		return False
	h = int.from_bytes(_h(firma[:32] + pub + mensaje), "little") % L
	return _iguales(_por(s, G), _suma(r, _por(h, a)))
