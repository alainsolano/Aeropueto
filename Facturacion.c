#include "Facturacion.h"
#include "Comun.h"
#include "Maleta.h"

void confirmarDatos(int signal) {
    (void)signal;
    if (maleta_embarcada_shm != NULL && sem_shm != SEM_FAILED) {
        sem_wait(sem_shm);
        int id_embarcada = *maleta_embarcada_shm;
        sem_post(sem_shm);

        printf("\n[Proceso Facturación] Confirmación recibida: La maleta #%d ha sido cargada en el avión. Informando al pasajero.\n\n",
               id_embarcada);
    }
}

void ejecutarFacturacion(void) {
    srand(time(NULL) ^ getpid());
    printf("[Proceso Facturación] Comienzo mi ejecución...\n");

    struct sigaction sa_usr1;
    memset(&sa_usr1, 0, sizeof(sa_usr1));
    sa_usr1.sa_handler = confirmarDatos;
    sigemptyset(&sa_usr1.sa_mask);
    sa_usr1.sa_flags = SA_RESTART;
    sigaction(SIGUSR1, &sa_usr1, NULL);

    const char *destinos[] = {"MAD", "BCN", "LON", "PAR", "BIO"};
    const char *contenidos[] = {"Ropa", "Libros y portátil", "Equipamiento deportivo", "Regalos"};
    int num_maleta = 0;

    while (continuar) {
        sleep(tiempo_aleatorio(3, 7));
        if (!continuar) break;

        Maleta m = crear_maleta(
            num_maleta,
            destinos[rand() % 5],
            10.0f + (float)(rand() % 140) / 10.0f,
            contenidos[rand() % 4],
            false
        );

        printf("[Proceso Facturación] Facturada maleta #%d (Destino: %s, Peso: %.1f kg). Enviando a clasificación...\n",
               m.id, m.destino, m.peso);

        if (mq_send(mq, (const char *)&m, sizeof(Maleta), 0) == -1) {
            if (errno == EINTR) break;
            perror("[Proceso Facturación] Error en mq_send");
            break;
        }

        num_maleta++;
    }

    sem_close(sem_shm);
    munmap(maleta_embarcada_shm, sizeof(int));
    close(shm_fd);
    mq_close(mq);

    printf("[Proceso Facturación] Finalizando ejecución.\n");
    exit(0);
}