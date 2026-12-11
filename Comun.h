#ifndef COMUN_H
#define COMUN_H

/* Se incluyen todas las librerias estandares necesarias para la implementacion */
#include <stdio.h>
#include <stdlib.h>
#include <stdbool.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <time.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/wait.h>
#include <sys/shm.h>
#include <sys/mman.h>
#include <pthread.h>
#include <semaphore.h>
#include <mqueue.h>

/* Constantes  compartidas */
#define QUEUE_NAME "/cola_equipajes"
#define SHM_NAME   "/shm_equipajes"
#define SEM_NAME   "/sem_shm_equipajes"
#define MAX_MSG    10

/* Variables globales compartidas */
extern pid_t pid_facturacion;
extern pid_t pid_clasificacion;

extern mqd_t mq;
extern int shm_fd;
extern int *maleta_embarcada_shm;
extern sem_t *sem_shm;

extern volatile sig_atomic_t continuar;

/* Prototipos de funciones auxiliares globales */
int tiempo_aleatorio(int min, int max);
void manejador_sigint(int sig);

#endif