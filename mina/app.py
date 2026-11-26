import pygame


def run() -> None:
	"""Open a minimal OpenGL window until the user closes it."""
	try:
		pygame.init()
		pygame.display.set_mode((800, 600), pygame.OPENGL | pygame.DOUBLEBUF)
		clock = pygame.time.Clock()

		running = True
		while running:
			for event in pygame.event.get():
				if event.type == pygame.QUIT:
					running = False
			clock.tick(60)
	finally:
		pygame.quit()
