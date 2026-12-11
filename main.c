#include "Comun.h"
#include "Maleta.h"
#include "Facturacion.h"
#include "Clasificacion.h"

pid_t pid_facturacion;
pid_t pid_clasificacion;

mqd_t mq;
int shm_fd;
int *maleta_embarcada_shm = NULL;
sem_t *sem_shm = SEM_FAILED;

volatile sig_atomic_t continuar = 1;

int tiempo_aleatorio(int min, int max) {
    return rand() % (max - min + 1) + min;
}

void manejador_sigint(int sig) {
    (void)sig;
    continuar = 0;
}

int main(void) {
    struct sigaction sa_int;
    memset(&sa_int, 0, sizeof(sa_int));
    sa_int.sa_handler = manejador_sigint;
    sigemptyset(&sa_int.sa_mask);
    sa_int.sa_flags = 0;
    sigaction(SIGINT, &sa_int, NULL);

    /* Limpieza preventiva por si quedan recursos de ejecuciones anteriores */
    mq_unlink(QUEUE_NAME);
    shm_unlink(SHM_NAME);
    sem_unlink(SEM_NAME);

    /* Cola de mensajes de máximo 10 huecos del tamaño de Maleta */
    struct mq_attr attr;
    attr.mq_flags = 0;
    attr.mq_maxmsg = MAX_MSG;
    attr.mq_msgsize = sizeof(Maleta);
    attr.mq_curmsgs = 0;

    mq = mq_open(QUEUE_NAME, O_CREAT | O_RDWR, 0666, &attr);
    if (mq == (mqd_t)-1) {
        perror("Error al crear cola de mensajes");
        exit(EXIT_FAILURE);
    }

    /* Memoria compartida para el ID de la maleta embarcada */
    shm_fd = shm_open(SHM_NAME, O_CREAT | O_RDWR, 0666);
    if (shm_fd == -1) {
        perror("Error al crear memoria compartida");
        mq_close(mq);
        mq_unlink(QUEUE_NAME);
        exit(EXIT_FAILURE);
    }

    if (ftruncate(shm_fd, sizeof(int)) == -1) {
        perror("Error en ftruncate");
        close(shm_fd);
        shm_unlink(SHM_NAME);
        mq_close(mq);
        mq_unlink(QUEUE_NAME);
        exit(EXIT_FAILURE);
    }

    maleta_embarcada_shm = mmap(NULL, sizeof(int), PROT_READ | PROT_WRITE, MAP_SHARED, shm_fd, 0);
    if (maleta_embarcada_shm == MAP_FAILED) {
        perror("Error en mmap");
        close(shm_fd);
        shm_unlink(SHM_NAME);
        mq_close(mq);
        mq_unlink(QUEUE_NAME);
        exit(EXIT_FAILURE);
    }

    /* Semáforo para exclusión mutua en memoria compartida */
    sem_shm = sem_open(SEM_NAME, O_CREAT, 0666, 1);
    if (sem_shm == SEM_FAILED) {
        perror("Error al crear semáforo de memoria compartida");
        munmap(maleta_embarcada_shm, sizeof(int));
        close(shm_fd);
        shm_unlink(SHM_NAME);
        mq_close(mq);
        mq_unlink(QUEUE_NAME);
        exit(EXIT_FAILURE);
    }

    pid_facturacion = fork();
    if (pid_facturacion < 0) {
        perror("Error en fork Facturación");
        exit(EXIT_FAILURE);
    }

    if (pid_facturacion != 0) {
        pid_clasificacion = fork();
        if (pid_clasificacion < 0) {
            perror("Error en fork Clasificación");
            exit(EXIT_FAILURE);
        }

        if (pid_clasificacion != 0) {
            /* Proceso Padre se queda esperando */
            printf("[Proceso Padre] Sistema iniciado. Pulse CTRL+C para detener...\n");
            while (wait(NULL) > 0 || errno == EINTR);

            sem_close(sem_shm);
            sem_unlink(SEM_NAME);

            munmap(maleta_embarcada_shm, sizeof(int));
            close(shm_fd);
            shm_unlink(SHM_NAME);

            mq_close(mq);
            mq_unlink(QUEUE_NAME);

            printf("[Proceso Padre] Recursos destruidos. Ejecución finalizada.\n");
        } else {
            ejecutarClasificacion();
        }
    } else {
        ejecutarFacturacion();
    }

    return 0;
}