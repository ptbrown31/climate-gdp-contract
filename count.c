#include <math.h>
#include <stdint.h>
/* Count the number of cuts strictly below each outcome. Tail sums then
   recover all 13 Yes counts without subsampling paths or history. */
void count(int n,int m,int dur, double known,const int32_t *idx,const double *past,
 const double *drag,const double *future,const double *cuts,int *res){
 for(int i=0;i<n;i++){
  const double *row=drag+m*idx[i];
  double f=future[i];
  for(int j=0;j<m;j++){
   double v=(past[j]+known+f-row[j])/dur;
   int k=(int)(10*v)-9;
   if(k<0)k=0;
   if(k>13)k=13;
   if(k>0 && v<=cuts[k-1])k--;
   else if(k<13 && v>cuts[k])k++;
   res[k]++;
  }
 }
}
