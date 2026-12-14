"""
DYper s - juego tipo dino de Chrome con personaje personalizable.

Estructura del archivo (de arriba hacia abajo):
  1. CONFIGURACION   -> constantes que podés tocar para cambiar la dificultad
  2. FUNCIONES       -> cargar personaje, elegir archivo, dibujar texto
  3. CLASES          -> Jugador y Obstaculo
  4. main()          -> bucle principal con 3 estados: "menu", "jugando", "game_over"
"""
import os
import random
import sys
import pygame

# ---------------------------------------------------------------- 1. CONFIGURACION
ANCHO, ALTO = 800, 400
SUELO_Y = 320              # altura (en pantalla) donde pisa el personaje
FPS = 67

ALTO_PERSONAJE = 70        # el personaje cargado se escala a esta altura
GRAVEDAD = 0.9             # cuanto mas alto, mas rapido cae
FUERZA_SALTO = -15         # cuanto mas negativo, mas alto salta

# las imagenes se buscan en la carpeta "assets", al lado de este archivo
CARPETA = os.path.dirname(os.path.abspath(__file__))
RUTA_PERSONAJE = os.path.join(CARPETA, "assets", "pers_predeterminado.png")
# imagenes de los dos obstaculos (se escalan a ALTO_OBSTACULO de alto)
ALTO_OBSTACULO = (60, 40)
RUTAS_OBSTACULOS = (os.path.join(CARPETA, "assets", "obstaculo1.png"), os.path.join(CARPETA, "assets", "obstaculo2.png"))

# imagenes del menu: el fondo y los 3 botones
RUTA_MENU_FONDO = os.path.join(CARPETA, "assets", "1_menu.png")
RUTA_FONDO_JUEGO = os.path.join(CARPETA, "assets", "fondo_pred.jpeg")
RUTAS_BOTONES = {"jugar": os.path.join(CARPETA, "assets", "2.png"), "personaje": os.path.join(CARPETA, "assets", "3.png"), "salir": os.path.join(CARPETA, "assets", "4.png")}
ANCHO_BOTON = 190          # ancho en pantalla de cada boton (el alto se calcula solo)
# posicion del CENTRO de cada boton, como fraccion de la pantalla:
# (0.5, 0.5) = justo en el medio; (0, 0) = esquina superior izquierda
POSICIONES_BOTONES = {"jugar": (0.84, 0.28), "personaje": (0.83, 0.54),"salir": (0.84, 0.77)}

VELOCIDAD_INICIAL = 7      # pixeles por frame que avanzan los obstaculos
VELOCIDAD_MAXIMA = 14
AUMENTO_VELOCIDAD = 0.002  # cuanto acelera el juego en cada frame

rgb = pygame.Color  # alias para no escribir pygame.Color cada vez
COLOR_FONDO = rgb(2, 13, 20)
COLOR_TEXTO = rgb(181, 5, 5)
COLOR_RESALTE = rgb(25, 181, 5)
COLOR_OBSTACULO = rgb(90, 90, 90)


# ---------------------------------------------------------------- 2. FUNCIONES
def personaje_por_defecto():
    """Carga assets/pers_predeterminado.png. Si el archivo no existe, dibuja un
    personaje simple para que el juego igual arranque."""
    img = cargar_personaje(RUTA_PERSONAJE)
    if img:
        return img
    ancho = 50
    img = pygame.Surface((ancho, ALTO_PERSONAJE), pygame.SRCALPHA)
    pygame.draw.rect(img, rgb(33, 185, 199), (0, 0, ancho, ALTO_PERSONAJE), border_radius=10)
    pygame.draw.circle(img, rgb(255, 255, 255), (ancho - 15, 20), 7)
    pygame.draw.circle(img, rgb(2, 13, 20), (ancho - 13, 20), 3)
    return img


def quitar_fondo(img, tolerancia=20, borde=1, borrar_huecos=True):
    """Vuelve transparente el fondo de la imagen. Hay que llamarla ANTES de
    achicar la imagen, asi el contorno queda limpio.
      tolerancia: cuanto puede variar cada canal de color (0-255) para
            considerarse fondo. Si sobra fondo, subila; si se come el
             personaje, bajala.
      borde: pixeles que se 'comen' del contorno para sacar el halo de color
             que queda entre el fondo y el personaje (0 = no comer nada).
      borrar_huecos: tambien borra el fondo encerrado dentro del personaje
             (entre un brazo y el cuerpo, por ejemplo)."""
    ancho, alto = img.get_size()

    # color de fondo = promedio de las esquinas que se parecen a la primera
    esquinas = [img.get_at(p) for p in ((0, 0), (ancho - 1, 0), (0, alto - 1), (ancho - 1, alto - 1))]
    if esquinas[0].a < 10:         # ya es transparente, no hay nada que quitar
        return img
    parecidas = [c for c in esquinas
                 if max(abs(c.r - esquinas[0].r), abs(c.g - esquinas[0].g), abs(c.b - esquinas[0].b)) <= tolerancia]
    n = len(parecidas)
    fondo = pygame.Color(sum(c.r for c in parecidas) // n,
                         sum(c.g for c in parecidas) // n,
                         sum(c.b for c in parecidas) // n, 255)

    # mascara de todos los pixeles parecidos al color de fondo (se hace en C, es rapida)
    parecidos = pygame.mask.from_threshold(img, fondo, (tolerancia, tolerancia, tolerancia, 255))

    if borrar_huecos:
        mascara_fondo = parecidos
    else:
        # solo el fondo conectado con los bordes de la imagen
        mascara_fondo = pygame.mask.Mask((ancho, alto))
        bordes = [(x, 0) for x in range(ancho)] + [(x, alto - 1) for x in range(ancho)] \
               + [(0, y) for y in range(alto)] + [(ancho - 1, y) for y in range(alto)]
        for pos in bordes:
            if parecidos.get_at(pos) and not mascara_fondo.get_at(pos):
                mascara_fondo.draw(parecidos.connected_component(pos), (0, 0))

    # el personaje es todo lo que no es fondo
    personaje = mascara_fondo.copy()
    personaje.invert()
    if personaje.count() == 0:     # no quedo nada: mejor devolver la imagen como estaba
        return img

    # comer 'borde' pixeles del contorno (saca el halo de color)
    for _ in range(borde):
        afuera = personaje.copy()
        afuera.invert()
        crecido = afuera.copy()
        for desplazamiento in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            crecido.draw(afuera, desplazamiento)
        personaje.erase(crecido, (0, 0))

    # borrar manchitas sueltas: nos quedamos con las partes grandes del personaje
    minimo = max(1, int(personaje.count() * 0.02))
    partes = personaje.connected_components(minimo)
    if partes:
        personaje = pygame.mask.Mask((ancho, alto))
        for parte in partes:
            personaje.draw(parte, (0, 0))

    # color promedio del personaje (para rellenar la zona transparente con un
    # color neutro; asi, al achicar, el contorno no se tine con el color del fondo)
    suma = [0, 0, 0]
    tomados = 0
    for _ in range(3000):
        pos = (random.randrange(ancho), random.randrange(alto))
        if personaje.get_at(pos):
            c = img.get_at(pos)
            suma[0] += c.r
            suma[1] += c.g
            suma[2] += c.b
            tomados += 1
            if tomados >= 500:
                break
    medio = tuple(v // max(1, tomados) for v in suma)

    resultado = pygame.Surface((ancho, alto), pygame.SRCALPHA)
    resultado.fill(medio + (0,))
    resultado.blit(personaje.to_surface(setsurface=img, unsetcolor=(0, 0, 0, 0)), (0, 0))
    return resultado


def cargar_personaje(ruta, alto=ALTO_PERSONAJE):
    """Carga una imagen, le quita el fondo y la escala a 'alto' pixeles de alto
    manteniendo la proporcion. Devuelve None si el archivo no se puede abrir."""
    try:
        img = pygame.image.load(ruta).convert_alpha()
    except (pygame.error, FileNotFoundError):
        return None
    img = quitar_fondo(img)
    proporcion = alto / img.get_height()
    ancho = max(1, int(img.get_width() * proporcion))
    return pygame.transform.smoothscale(img, (ancho, alto))


def cargar_obstaculos():
    """Devuelve una lista con las 2 imagenes de obstaculos. Si falta alguna,
    usa un rectangulo en su lugar para que el juego igual arranque."""
    imagenes = []
    for i, ruta in enumerate(RUTAS_OBSTACULOS):
        alto = ALTO_OBSTACULO[i]
        img = cargar_personaje(ruta, alto)
        if img is None:
            img = pygame.Surface((30 + i * 20, alto), pygame.SRCALPHA)
            pygame.draw.rect(img, COLOR_OBSTACULO, img.get_rect(), border_radius=4)
        imagenes.append(img)
    return imagenes


def cargar_fondo(ruta):
    """Carga una imagen de fondo y la ajusta al tamaño de la ventana (una sola vez).
    Devuelve None si no la encuentra."""
    try:
        img = pygame.image.load(ruta).convert()
    except (pygame.error, FileNotFoundError) as error:
        print("No se pudo cargar el fondo:", error)
        return None
    return pygame.transform.smoothscale(img, (ANCHO, ALTO))


def elegir_archivo():
    """Abre el explorador de archivos de Windows y devuelve la ruta elegida."""
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError:
        return None
    raiz = tk.Tk()
    raiz.withdraw()                      # ocultamos la ventanita vacia de tkinter
    raiz.attributes("-topmost", True)    # el dialogo aparece por encima del juego
    ruta = filedialog.askopenfilename(
        title="Elegí tu personaje",
        filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.bmp *.gif")],
    )
    raiz.destroy()
    return ruta or None


def dibujar_texto(pantalla, texto, fuente, color, centro_x, y):
    """Dibuja un texto centrado horizontalmente en centro_x."""
    superficie = fuente.render(texto, True, color)
    pantalla.blit(superficie, (centro_x - superficie.get_width() // 2, y))


# ---------------------------------------------------------------- 3. CLASES
class Jugador:
    def __init__(self, imagen):
        self.imagen = imagen
        self.rect = imagen.get_rect(midbottom=(120, SUELO_Y))
        self.vel_y = 0
        self.en_suelo = True

    def saltar(self):
        if self.en_suelo:
            self.vel_y = FUERZA_SALTO
            self.en_suelo = False

    def actualizar(self):
        # la gravedad aumenta la velocidad vertical en cada frame
        self.vel_y += GRAVEDAD
        self.rect.y += self.vel_y
        # si toca el suelo, se frena
        if self.rect.bottom >= SUELO_Y:
            self.rect.bottom = SUELO_Y
            self.vel_y = 0
            self.en_suelo = True

    def hitbox(self):
        # hitbox un poco mas chica que la imagen, para que sea mas justo
        return self.rect.inflate(-self.rect.width * 0.3, -self.rect.height * 0.15)

    def dibujar(self, pantalla):
        pantalla.blit(self.imagen, self.rect)


class Obstaculo:
    def __init__(self, imagen):
        self.imagen = imagen
        # aparece justo afuera de la pantalla, a la derecha, apoyado en el suelo
        self.rect = imagen.get_rect(bottomleft=(ANCHO, SUELO_Y))

    def actualizar(self, velocidad):
        self.rect.x -= velocidad

    def hitbox(self):
        # un poco mas chica que la imagen, para que sea mas justo
        return self.rect.inflate(-self.rect.width * 0.2, -self.rect.height * 0.15)

    def dibujar(self, pantalla):
        pantalla.blit(self.imagen, self.rect)


class Boton:
    """Un boton del menu: tiene su imagen, su posicion y se agranda al pasar el mouse."""
    def __init__(self, nombre, texto, fuente):
        try:
            img = pygame.image.load(RUTAS_BOTONES[nombre]).convert_alpha()
            # recortar el margen transparente: nos quedamos solo con la parte dibujada
            recorte = img.get_bounding_rect(20)
            img = img.subsurface(recorte).copy()
            # recortar el margen transparente: nos quedamos solo con la parte dibujada
            recorte = img.get_bounding_rect(20)
            img = img.subsurface(recorte).copy()
            alto = int(img.get_height() * ANCHO_BOTON / img.get_width())
            img = pygame.transform.smoothscale(img, (ANCHO_BOTON, alto))
        except (pygame.error, FileNotFoundError):
            # plan B: si falta la imagen, dibuja un boton simple con texto
            img = pygame.Surface((ANCHO_BOTON, 50), pygame.SRCALPHA)
            pygame.draw.rect(img, rgb(90, 90, 90), img.get_rect(), border_radius=20)
            letras = fuente.render(texto, True, COLOR_RESALTE)
            img.blit(letras, letras.get_rect(center=img.get_rect().center))

        self.nombre = nombre
        self.normal = img
        # version un 8% mas grande, que se muestra cuando el mouse esta encima
        self.grande = pygame.transform.smoothscale(
            img, (int(img.get_width() * 1.08), int(img.get_height() * 1.08)))
        fx, fy = POSICIONES_BOTONES[nombre]
        self.rect = img.get_rect(center=(int(ANCHO * fx), int(ALTO * fy)))

    def dibujar(self, pantalla, mouse_encima):
        imagen = self.grande if mouse_encima else self.normal
        pantalla.blit(imagen, imagen.get_rect(center=self.rect.center))


# ---------------------------------------------------------------- 4. JUEGO
def main():
    pygame.init()
    # SCALED + RESIZABLE: el juego se dibuja siempre en 800x400 y pygame lo
    # estira solo si maximizás la ventana (no hace falta manejar VIDEORESIZE)
    pantalla = pygame.display.set_mode((ANCHO, ALTO), pygame.SCALED | pygame.RESIZABLE)
    pygame.display.set_caption("DYper s")
    reloj = pygame.time.Clock()

    fuente_titulo = pygame.font.SysFont("segoeuiblack", 56, bold=True)
    fuente_texto = pygame.font.SysFont("segoeuiblack", 24)
    fuente_chica = pygame.font.SysFont("segoeuiblack", 18)

    fondo_menu = cargar_fondo("DYNO/assets/1_menu.png")
    fondo_juego = cargar_fondo("DYNO/assets/fondo_pred.png")
    botones = [Boton("jugar", "START", fuente_texto), Boton("personaje", "CHARACTER", fuente_texto), Boton("salir", "EXIT", fuente_texto)]

    imagen_personaje = personaje_por_defecto()
    imagenes_obstaculos = cargar_obstaculos()
    estado = "menu"
    record = 0

    # variables de la partida (se reinician en nueva_partida)
    jugador = obstaculos = None
    velocidad = puntaje = separacion = 0
    scroll_suelo = 0

    def nueva_partida():
        nonlocal jugador, obstaculos, velocidad, puntaje, separacion, scroll_suelo
        jugador = Jugador(imagen_personaje)
        obstaculos = []
        velocidad = VELOCIDAD_INICIAL
        puntaje = 0.0
        separacion = 500
        scroll_suelo = 0

    def boton_en(posicion):
        """Devuelve el boton que esta bajo 'posicion' (o None). Si por algun motivo
        hay dos superpuestos, elige el que tiene el centro mas cerca del mouse."""
        tocados = [b for b in botones if b.rect.collidepoint(posicion)]
        if not tocados:
            return None
        return min(tocados, key=lambda b: (b.rect.centerx - posicion[0]) ** 2 + (b.rect.centery - posicion[1]) ** 2)

    def cargar_nuevo_personaje():
        nonlocal imagen_personaje
        ruta = elegir_archivo()
        if ruta:
            nueva = cargar_personaje(ruta)
            if nueva:
                imagen_personaje = nueva

    while True:
        # ------------------------------------------------ EVENTOS
        for evento in pygame.event.get():
            # click izquierdo sobre un boton del menu
            if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1 and estado == "menu":
                for boton in botones:
                    if boton.rect.collidepoint(evento.pos):
                        if boton.nombre == "jugar":
                            nueva_partida()
                            estado = "jugando"
                        elif boton.nombre == "personaje":
                            cargar_nuevo_personaje()
                        elif boton.nombre == "salir":
                            pygame.quit()
                            sys.exit()
            if evento.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if evento.type == pygame.KEYDOWN:
                if estado == "menu":
                    if evento.key == pygame.K_RETURN:
                        nueva_partida()
                        estado = "jugando"
                    elif evento.key == pygame.K_c:
                        cargar_nuevo_personaje()

                elif estado == "jugando":
                    if evento.key in (pygame.K_SPACE, pygame.K_UP):
                        jugador.saltar()

                elif estado == "game_over":
                    if evento.key == pygame.K_RETURN:
                        nueva_partida()
                        estado = "jugando"
                    elif evento.key == pygame.K_c:
                        cargar_nuevo_personaje()
                    elif evento.key == pygame.K_ESCAPE:
                        estado = "menu"

        # ------------------------------------------------ ACTUALIZAR
        if estado == "jugando":
            jugador.actualizar()
            velocidad = min(velocidad + AUMENTO_VELOCIDAD, VELOCIDAD_MAXIMA)
            puntaje += velocidad * 0.05
            scroll_suelo = (scroll_suelo + velocidad) % 40

            # crear un obstaculo nuevo cuando el ultimo ya avanzo lo suficiente
            if not obstaculos or obstaculos[-1].rect.x < ANCHO - separacion:
                obstaculos.append(Obstaculo(random.choice(imagenes_obstaculos)))
                separacion = random.randint(350, 600) + int(velocidad * 10)

            for obs in obstaculos:
                obs.actualizar(velocidad)
                if jugador.hitbox().colliderect(obs.hitbox()):
                    estado = "game_over"
                    record = max(record, int(puntaje))

            # borrar los que ya salieron por la izquierda
            obstaculos = [o for o in obstaculos if o.rect.right > 0]

        # ------------------------------------------------ DIBUJAR
        pantalla.fill(COLOR_FONDO)
        centro = ANCHO // 2

        if estado == "menu":
            if fondo_menu:
                pantalla.blit(fondo_menu, (0, 0))
            boton_encima = boton_en(pygame.mouse.get_pos())
            for boton in botones:
                boton.dibujar(pantalla, boton is boton_encima)

        else:
            if fondo_juego:
                pantalla.blit(fondo_juego, (0, 0))
            # suelo con rayitas que se mueven para dar sensacion de avance
            pygame.draw.line(pantalla, COLOR_TEXTO, (0, SUELO_Y), (ANCHO, SUELO_Y), 2)
            for x in range(-40, ANCHO, 40):
                pygame.draw.line(pantalla, (190, 190, 190),
                                 (x - scroll_suelo, SUELO_Y + 12), (x - scroll_suelo + 15, SUELO_Y + 12), 2)

            jugador.dibujar(pantalla)
            for obs in obstaculos:
                obs.dibujar(pantalla)

            texto = fuente_texto.render(f"Puntaje: {int(puntaje)}   Récord: {record}", True, COLOR_TEXTO)
            pantalla.blit(texto, (20, 15))

            if estado == "game_over":
                dibujar_texto(pantalla, "GAME OVER", fuente_titulo, COLOR_TEXTO, centro, 100)
                dibujar_texto(pantalla, "ENTER reintentar   |   C cambiar personaje   |   ESC menú",
                              fuente_chica, COLOR_TEXTO, centro, 180)

        pygame.display.flip()
        reloj.tick(FPS)


if __name__ == "__main__":
    main()
