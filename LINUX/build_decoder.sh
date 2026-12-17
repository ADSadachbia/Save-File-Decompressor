#!/usr/bin/env bash
# Compila un descompresor de Kraken (Oodle) para Linux a partir del proyecto abierto "ooz".
# Requisitos: g++ y git  (sudo apt install g++ git)
set -e
cd "$(dirname "$0")"
OOZ_COMMIT="05038060aa68f9187ae9923b2388ca8db40e58d1"
if [ ! -d ooz_src ]; then git clone https://github.com/powzix/ooz.git ooz_src; fi
git -C ooz_src checkout -q "$OOZ_COMMIT"
mkdir -p build
cat > build/stdafx.h <<'HDR'
#pragma once
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
#include <stdint.h>
#include <x86intrin.h>
typedef unsigned char byte;
typedef unsigned char uint8;
typedef unsigned int uint32;
typedef unsigned long long uint64;
typedef long long int64;
typedef int int32;
typedef unsigned short uint16;
typedef short int16;
typedef unsigned int uint;
#define __int64 long long
static inline unsigned char _BitScanReverse(unsigned long*i,unsigned long x){ if(!(uint32)x) return 0; *i=31-__builtin_clz((uint32)x); return 1;}
static inline unsigned char _BitScanForward(unsigned long*i,unsigned long x){ if(!(uint32)x) return 0; *i=__builtin_ctz((uint32)x); return 1;}
#undef _rotl
static inline uint32 _rotl(uint32 x,int n){ return (x<<n)|(x>>((32-n)&31)); }
static inline uint16 _byteswap_ushort(uint16 x){ return __builtin_bswap16(x); }
static inline uint32 _byteswap_ulong(uint32 x){ return __builtin_bswap32(x); }
static inline uint64 _byteswap_uint64(uint64 x){ return __builtin_bswap64(x); }
#define __forceinline inline __attribute__((always_inline))
#define __declspec(x)
HDR
# solo la parte del descompresor (hasta antes de la función main de Windows)
head -n 4152 ooz_src/kraken.cpp > build/k.cpp
cat >> build/k.cpp <<'CPP'

// formatos que no necesitamos (LZNA y BitKnit): vacíos
int LZNA_DecodeQuantum(byte *dst, byte *dst_end, byte *dst_start, const byte *src, const byte *src_end, struct LznaState *lut) { return -1; }
void LZNA_InitLookup(struct LznaState *lut) {}
void BitknitState_Init(struct BitknitState *bk) {}
size_t Bitknit_Decode(const byte *src, const byte *src_end, byte *dst, byte *dst_end, byte *dst_start, struct BitknitState *bk) { return (size_t)-1; }

// descompresión que devuelve cuántos bytes de entrada usó realmente
int Kraken_DecompressInfo(const byte *src, size_t src_len, byte *dst, size_t dst_len, size_t *consumed) {
  KrakenDecoder *dec = Kraken_Create();
  int offset = 0; size_t used = 0;
  while (dst_len != 0) {
    if (!Kraken_DecodeStep(dec, dst, offset, dst_len, src, src_len)) { *consumed = used; Kraken_Destroy(dec); return -1; }
    if (dec->src_used == 0) { *consumed = used; Kraken_Destroy(dec); return -2; }
    src += dec->src_used; src_len -= dec->src_used; used += dec->src_used;
    dst_len -= dec->dst_used; offset += dec->dst_used;
  }
  *consumed = used; Kraken_Destroy(dec);
  return offset;
}
CPP
cat > build/drv.cpp <<'CPP'
// uso: kdec <archivo> <offset_inicio> <tamaño_descomprimido> <salida>
#include <stdio.h>
#include <stdlib.h>
typedef unsigned char byte;
int Kraken_DecompressInfo(const byte *src, size_t src_len, byte *dst, size_t dst_len, size_t *consumed);
int main(int argc,char**argv){
  if(argc<5){fprintf(stderr,"uso: kdec archivo offset tam_descomprimido salida\n");return 1;}
  FILE*f=fopen(argv[1],"rb"); if(!f){perror("abrir");return 1;}
  fseek(f,0,SEEK_END); long n=ftell(f); fseek(f,0,SEEK_SET);
  byte*in=(byte*)calloc(n+4096,1); if(fread(in,1,n,f)!=(size_t)n){return 1;} fclose(f);
  long off=atol(argv[2]); size_t un=atol(argv[3]);
  byte*out=(byte*)calloc(un+4096,1); size_t used=0;
  int r=Kraken_DecompressInfo(in+off,n-off,out,un,&used);
  printf("status=%s unpacked=%d consumed=%zu\n", r==(int)un?"ok":"error", r, used);
  if(r==(int)un){FILE*o=fopen(argv[4],"wb");fwrite(out,1,un,o);fclose(o);return 0;}
  return 2;
}
CPP
cd build && g++ -O1 -fpermissive -w -msse4.1 -mssse3 -include stdafx.h -I. -c k.cpp -o k.o && g++ -O1 -w -c drv.cpp -o drv.o && g++ k.o drv.o -o ../kdec && cd .. && echo "Compilado: $(pwd)/kdec"
