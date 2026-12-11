#include "Clasificacion.h"
#include "Comun.h"
#include "Maleta.h"

static sem_t sem_clasificacion;
static sem_t sem_carga;

void* escanear(void* arg) {
    Maleta *m = (Maleta *)arg;
    if (m->escaneado == false) {
        printf("[Hilo Escaneo] Comienza el escaneo de la maleta #%d...\n", m->id);
        sleep(tiempo_aleatorio(1, 3));
        printf("[Hilo Escaneo] La maleta #%d contiene: %s\n", m->id, m->contenido);
        m->escaneado = true;

        printf("[Hilo Escaneo] Maleta #%d escaneada, enviando maleta para ser clasificada...\n", m->id);
        sem_post(&sem_clasificacion);
    } else {
        printf("[Hilo Escaneo] Esta maleta ya ha sido escaneada anteriormente.\n");
    }
    pthread_exit(NULL);
}

void* clasificar(void* arg) {
    Maleta *m = (Maleta *)arg;

    sem_wait(&sem_clasificacion);

    printf("[Hilo Clasificación] Comienza la clasificación de la maleta #%d para el vuelo destino %s...\n",
           m->id, m->destino);
    sleep(tiempo_aleatorio(2, 4));
    printf("[Hilo Clasificación] Maleta #%d clasificada, enviando para la carga...\n", m->id);

    sem_post(&sem_carga);
    pthread_exit(NULL);
}

void* cargar(void* arg) {
    Maleta *m = (Maleta *)arg;

    sem_wait(&sem_carga);

    printf("[Hilo Carga] Cargando la maleta #%d para el vuelo destino %s...\n", m->id, m->destino);
    sleep(tiempo_aleatorio(1, 3));

    /* Escritura en memoria compartida protegida por semáforo */
    sem_wait(sem_shm);
    *maleta_embarcada_shm = m->id;
    sem_post(sem_shm);

    printf("[Hilo Carga] Maleta #%d cargada, notificando a facturación...\n", m->id);
    kill(pid_facturacion, SIGUSR1);

    pthread_exit(NULL);
}

void ejecutarClasificacion(void) {
    srand(time(NULL) ^ getpid());
    printf("[Proceso Clasificación] Comienzo mi ejecución...\n");

    sem_init(&sem_clasificacion, 0, 0);
    sem_init(&sem_carga, 0, 0);

    Maleta maleta_recibida;
    pthread_t th_escaneo, th_clasif, th_carga;

    while (continuar) {
        ssize_t bytes = mq_receive(mq, (char *)&maleta_recibida, sizeof(Maleta), NULL);
        if (bytes < 0) {
            if (errno == EINTR) break;
            perror("[Proceso Clasificación] Error en mq_receive");
            break;
        }

        printf("\n[Proceso Clasificación] Maleta #%d recibida de la cola.\n", maleta_recibida.id);

        pthread_create(&th_escaneo, NULL, escanear, (void *)&maleta_recibida);
        pthread_create(&th_clasif, NULL, clasificar, (void *)&maleta_recibida);
        pthread_create(&th_carga, NULL, cargar, (void *)&maleta_recibida);

        pthread_join(th_escaneo, NULL);
        pthread_join(th_clasif, NULL);
        pthread_join(th_carga, NULL);
    }

    sem_destroy(&sem_clasificacion);
    sem_destroy(&sem_carga);
    sem_close(sem_shm);
    munmap(maleta_embarcada_shm, sizeof(int));
    close(shm_fd);
    mq_close(mq);

    printf("[Proceso Clasificación] Finalizando ejecución.\n");
    exit(0);
}