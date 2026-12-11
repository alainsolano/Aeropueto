#include "Maleta.h"
#include <stdio.h>
#include <string.h>

Maleta crear_maleta(int id, const char* destino, float peso, const char* contenido, bool escaneado) {
    Maleta m;
    m.id = id;

    strncpy(m.destino, destino, sizeof(m.destino) - 1);
    m.destino[sizeof(m.destino) - 1] = '\0';

    m.peso = peso;

    strncpy(m.contenido, contenido, sizeof(m.contenido) - 1);
    m.contenido[sizeof(m.contenido) - 1] = '\0';

    m.escaneado = escaneado;
    return m;
}

void imprimir_maleta(const Maleta *m) {
    if (m != NULL) {
        printf("Maleta #%d | Destino: %s | Peso: %.1f kg | Contenido: %s | Escaneada: %s\n",
               m->id, m->destino, m->peso, m->contenido, m->escaneado ? "Sí" : "No");
    }
}