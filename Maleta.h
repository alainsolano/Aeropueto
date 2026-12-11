#ifndef MALETA_H
#define MALETA_H

#include <stdbool.h>

typedef struct {
    int id;
    char destino[32];
    float peso;
    char contenido[64];
    bool escaneado;
} Maleta;

Maleta crear_maleta(int id, const char* destino, float peso, const char* contenido, bool escaneado);
void imprimir_maleta(const Maleta *m);

#endif