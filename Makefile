# Control de equipajes de un aeropuerto · Modelo A
#   make        compila el programa
#   make run    compila y ejecuta (Ctrl+C para terminar)
#   make clean  borra lo compilado

CC      = gcc
CFLAGS  = -Wall -Wextra -std=gnu11 -g
LDLIBS  = -lrt -pthread

TARGET  = aeropuerto
SRCS    = main.c Facturacion.c Clasificacion.c Maleta.c
OBJS    = $(SRCS:.c=.o)

.PHONY: all run clean

all: $(TARGET)

$(TARGET): $(OBJS)
	$(CC) $(CFLAGS) -o $@ $^ $(LDLIBS)

# Cada módulo se recompila solo si cambia su .c o alguno de sus .h
main.o:          main.c Comun.h Maleta.h Facturacion.h Clasificacion.h
Facturacion.o:   Facturacion.c Facturacion.h Comun.h Maleta.h
Clasificacion.o: Clasificacion.c Clasificacion.h Comun.h Maleta.h
Maleta.o:        Maleta.c Maleta.h

%.o: %.c
	$(CC) $(CFLAGS) -pthread -c $< -o $@

run: $(TARGET)
	./$(TARGET)

clean:
	rm -f $(OBJS) $(TARGET)
