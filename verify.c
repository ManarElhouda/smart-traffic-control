// Vérification : le code C de model.h donne-t-il les mêmes classes que Python ?
// gcc -O2 verify.c -lm -o verify && ./verify
#include <stdio.h>
#include "model.h"
#include "test_vectors.h"
int main(void) {
  int same = 0;
  for (int n = 0; n < N_TEST; n++) {
    float conf;
    int c = classify(&TEST_RAW[n * WIN * 6], &conf);
    same += (c == TEST_PY[n]);
  }
  printf("C = Python : %d / %d fenetres identiques (%.1f %%)\n", same, N_TEST, 100.0 * same / N_TEST);
  return same == N_TEST ? 0 : 1;
}
