/* Host-only, one-shot MQTT 3.1.1 QoS 1 smoke test.
 * No console access, commands, discovery, retained messages, or subscriptions.
 * Plaintext MQTT only; use a trusted private LAN and a scoped test account. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <netdb.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

#define MAX_PACKET 4096
#define TIMEOUT_MS 3000
typedef struct { unsigned char bytes[MAX_PACKET]; size_t len; } packet;

static int add(packet *p, const void *data, size_t n) {
    if (n > sizeof p->bytes - p->len) return -1;
    memcpy(p->bytes+p->len, data, n);
    p->len += n;
    return 0;
}
static int byte(packet *p, unsigned char value) { return add(p, &value, 1); }
static int mqtt_string(packet *p, const char *s) {
    size_t n = strlen(s);
    if (n > UINT16_MAX) return -1;
    unsigned char prefix[2] = {(unsigned char)(n>>8), (unsigned char)n};
    return add(p,prefix,2) || add(p,s,n) ? -1 : 0;
}
static int send_all(int fd, const void *buf, size_t n) {
    const unsigned char *p = buf;
    while (n) {
        ssize_t r = send(fd,p,n,0);
        if (r < 0 && errno == EINTR) continue;
        if (r <= 0) return -1;
        p += r; n -= (size_t)r;
    }
    return 0;
}
static int recv_all(int fd, void *buf, size_t n) {
    unsigned char *p = buf;
    while (n) {
        ssize_t r = recv(fd,p,n,0);
        if (r < 0 && errno == EINTR) continue;
        if (r <= 0) return -1;
        p += r; n -= (size_t)r;
    }
    return 0;
}
static int send_packet(int fd, unsigned char type, const packet *p) {
    unsigned char h[5] = {type}; size_t count=1, len=p->len;
    do {
        unsigned char b=(unsigned char)(len%128);
        len/=128;
        if (len) b|=0x80;
        h[count++]=b;
    } while(len);
    return send_all(fd,h,count) || send_all(fd,p->bytes,p->len) ? -1 : 0;
}
static int open_broker(const char *host, const char *port) {
    struct addrinfo hint={0}, *addresses=NULL;
    hint.ai_socktype=SOCK_STREAM; hint.ai_family=AF_UNSPEC;
    if (getaddrinfo(host,port,&hint,&addresses)!=0) return -1;
    int fd=-1;
    for (struct addrinfo *a=addresses;a;a=a->ai_next) {
        int s=socket(a->ai_family,a->ai_socktype,a->ai_protocol);
        if (s<0) continue;
        int flags=fcntl(s,F_GETFL,0);
        if (flags<0 || fcntl(s,F_SETFL,flags|O_NONBLOCK)<0) { close(s); continue; }
        int rc=connect(s,a->ai_addr,a->ai_addrlen);
        if (rc<0 && errno==EINPROGRESS) {
            struct pollfd pollset={.fd=s,.events=POLLOUT};
            rc=poll(&pollset,1,TIMEOUT_MS);
            int err=0; socklen_t n=sizeof err;
            rc=(rc>0 && getsockopt(s,SOL_SOCKET,SO_ERROR,&err,&n)==0 && err==0)?0:-1;
        }
        struct timeval tv={.tv_sec=TIMEOUT_MS/1000,.tv_usec=0};
        if (rc==0 && fcntl(s,F_SETFL,flags)==0 &&
            setsockopt(s,SOL_SOCKET,SO_RCVTIMEO,&tv,sizeof tv)==0 &&
            setsockopt(s,SOL_SOCKET,SO_SNDTIMEO,&tv,sizeof tv)==0) {
            fd=s; break;
        }
        close(s);
    }
    freeaddrinfo(addresses);
    return fd;
}
static int valid_id(const char *s) {
    size_t n=strlen(s);
    if (!n || n>48) return 0;
    for (size_t i=0;i<n;i++) {
        char c=s[i];
        if (!((c>='a'&&c<='z')||(c>='0'&&c<='9')||c=='_'||c=='-')) return 0;
    }
    return 1;
}
int main(void) {
    const char *host=getenv("PS5A_MQTT_HOST"), *port=getenv("PS5A_MQTT_PORT");
    const char *user=getenv("PS5A_MQTT_USER"), *pass=getenv("PS5A_MQTT_PASSWORD");
    const char *id=getenv("PS5A_DEVICE_ID"), *tls=getenv("PS5A_MQTT_TLS");
    if (!id || !*id) id="host_test";
    if (!port || !*port) port="1883";
    if (tls && strcmp(tls,"0")!=0) {
        fputs("This host probe supports plaintext only; use the TLS-capable bridge instead.\n",stderr);
        return 2;
    }
    if (!host || !*host || !valid_id(id)) {
        fputs("Set PS5A_MQTT_HOST and a valid PS5A_DEVICE_ID.\n",stderr); return 2;
    }
    if (user && !*user) user=NULL;
    if (pass && !*pass) pass=NULL;
    if (pass && !user) { fputs("MQTT password requires a username.\n",stderr); return 2; }
    char *end=NULL;
    long pnum=strtol(port,&end,10);
    if (!*port || !end || *end || pnum<1 || pnum>65535) {
        fputs("Invalid broker port.\n",stderr); return 2;
    }
    if (user) fputs("Warning: plaintext MQTT; credentials are not encrypted.\n",stderr);
    signal(SIGPIPE,SIG_IGN);
    char client[96], topic[96];
    snprintf(client,sizeof client,"ps5a-test-%s-%ld",id,(long)getpid());
    snprintf(topic,sizeof topic,"ps5_assistant/%s/smoke_test",id);
    packet connect_body={0}, publish_body={0}, empty={0};
    unsigned char flags=(unsigned char)(2|(user?0x80:0)|(pass?0x40:0));
    const unsigned char keepalive[]={0,10};
    const char payload[]="{\"source\":\"linux_host\",\"event\":\"startup_probe\",\"version\":\"0.1.1-dev\"}";
    if (mqtt_string(&connect_body,"MQTT") || byte(&connect_body,4) ||
        byte(&connect_body,flags) || add(&connect_body,keepalive,2) ||
        mqtt_string(&connect_body,client) ||
        (user && mqtt_string(&connect_body,user)) ||
        (pass && mqtt_string(&connect_body,pass)) ||
        mqtt_string(&publish_body,topic) || byte(&publish_body,0) ||
        byte(&publish_body,1) || add(&publish_body,payload,sizeof payload-1)) {
        fputs("MQTT configuration exceeds probe limits.\n",stderr); return 2;
    }
    int fd=open_broker(host,port);
    if (fd<0) { fputs("Broker connection failed.\n",stderr); return 3; }
    unsigned char ack[4];
    if (send_packet(fd,0x10,&connect_body) || recv_all(fd,ack,sizeof ack) ||
        ack[0]!=0x20 || ack[1]!=2 || ack[2]!=0 || ack[3]!=0) {
        fputs("Broker rejected CONNECT or did not reply.\n",stderr); close(fd); return 4;
    }
    if (send_packet(fd,0x32,&publish_body) || recv_all(fd,ack,sizeof ack) ||
        ack[0]!=0x40 || ack[1]!=2 || ack[2]!=0 || ack[3]!=1) {
        fputs("PUBLISH was not acknowledged.\n",stderr); close(fd); return 5;
    }
    (void)send_packet(fd,0xe0,&empty);
    close(fd);
    printf("PASS: MQTT CONNECT + QoS 1 PUBACK on %s (Linux host only).\n",topic);
    return 0;
}
