// Revolved tea cup, perspective rays and a rippled dark water surface.
// Input label is a front print. Coordinates are in cup radii.
#include <math.h>
#include <stdint.h>
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif
typedef struct {float x,y,z;} V;
static inline V v(float x,float y,float z){return (V){x,y,z};}
static inline V add(V a,V b){return v(a.x+b.x,a.y+b.y,a.z+b.z);}
static inline V mul(V a,float k){return v(a.x*k,a.y*k,a.z*k);}
static inline float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static inline V unit(V a){return mul(a,1/sqrtf(dot(a,a)));}
static inline float clamp(float x){return fmaxf(0,fminf(1,x));}
static inline float sq(float x){return x*x;}
static inline float bell(float x){return expf(-x*x);}
static inline float hash(uint32_t i){i^=i>>16;i*=0x7feb352du;i^=i>>15;i*=0x846ca68bu;i^=i>>16;return i/4294967296.f;}
static const V gold={1,.59,.25},jade={.21,.86,.79};
// height and radius pairs, including recessed lid and rolled lip
static const float shape[][2]={{0,.68},{.025,.71},{.075,.71},{.086,.70},{2.64,.967},
 {2.65,1},{2.665,1.016},{2.71,1.016},{2.724,1.012},{2.739,.983},{2.81,.977},
 {2.832,.95},{2.84,.891},{2.86,.87},{3.033,.835},{3.05,.81},{3.05,.749},{2.976,.716},{2.97,.70},{2.97,0}};
static float ridge(float x){
 float total=0;
 for(int i=0;i<7;i++){
  int k=(int)floorf(x);float f=x-k;f=f*f*(3-2*f);
  total+=(hash(k)*(1-f)+hash(k+1)*f)/(1<<i);
  x=x*2.1f+83;
 }
 return total;
}
static V trace(V o,V d,float t,float light,const uint8_t *label,float *depth){
 float best=1000; int id=-1; V n={0};
 for(int i=0;i<19;i++){
  float h=shape[i][0],r=shape[i][1],dh=shape[i+1][0]-h,dr=shape[i+1][1]-r;
  if(dh==0||i==18){
   if(fabsf(d.y)<1e-6f)continue;
   float k=((i==18?2.976f:h)-o.y)/d.y,q=sq(o.x+k*d.x)+sq(o.z+k*d.z);
   if(k>0&&k<best&&q<=sq(r)&&q>=sq(r+dr)){best=k;id=i;n=v(0,1,0);}
   continue;
  }
  float a=dr/dh,b=r+(o.y-h)*a,A=d.x*d.x+d.z*d.z-sq(a*d.y);
  float B=o.x*d.x+o.z*d.z-b*a*d.y,C=o.x*o.x+o.z*o.z-b*b,D=B*B-A*C;
  if(D<0||fabsf(A)<1e-8f)continue;
  for(int s=-1;s<=1;s+=2){
   float k=(-B+s*sqrtf(D))/A,y=o.y+d.y*k-h;
   if(k<=0||k>=best||y<0||y>dh)continue;
   id=i;best=k;n=unit(mul(v(o.x+d.x*k,-a*(r+a*y),o.z+d.z*k),dh<0?-1:1));break;
  }
 }
 *depth=best;
 if(id<0){
  float u=d.x+.33f+.09f*sinf(t*.65f),h=d.y;
  float haze=.12f*bell((h-.07f)*2.7f)*(.64f+.33f*cosf(13*u+h*5)+.14f*sinf(23*u+8*h));
  V env=mul(jade,haze+.003f);
  env=add(env,mul(gold,.76f*bell(u*4)*bell(h*3)+6*bell(u*21)*bell(h*21)));
  for(int i=0;i<4&&h<.24f;i++){
   float z=h-.115f*ridge(6*d.x+34.3f*i+t*.008f*i)+.025f*i;
   float mist=.24f+.4f*bell((h-.01f)*26);
   env=mul(env,1-(1-mist)*clamp(-160*z));
  }
  return env;
 }
 V p=add(o,mul(d,best)),albedo=v(.009,.045,.034);
 float angle=atan2f(p.x,p.z),gloss=.38f;
 if(id<=3){
  albedo=v(.83,.83,.77);gloss=.052f;
  float u=.5f+angle*.46f,w=(2.64f-p.y)/2.554f;
  if(id==3&&fabsf(angle)<1.08f){
   const uint8_t *l=label+3*(1024*(int)(1023*clamp(w))+(int)(1023*clamp(u)));
   V c=v(sq(l[0]/255.f),sq(l[1]/255.f),sq(l[2]/255.f));
   float k=clamp((1.08f-fabsf(angle))*11);
   albedo=add(mul(c,k),mul(albedo,1-k));
  }
  // Tiny beads cling to the print, with a curved normal and a wet edge.
  float x=angle*26,y=p.y*29;
  unsigned seed=(int)floorf(x)*371u+(int)y;
  float dx=x-floorf(x)-.5f,dy=y-floorf(y)-.5f;
  float rad=.04f+.32f*powf(hash(seed),5);
  if(dx*dx+dy*dy<rad*rad&&hash(seed+832)> .45f){
   n=unit(add(n,mul(v(dx*n.z,dy,-dx*n.x),1.6f/rad)));gloss=.8f;
  }
 }
 V l=unit(v(light,.47f,.55f)),ref=add(d,mul(n,-2*dot(n,d)));
 float f=clamp(1+dot(n,d)),edge=f*f*f,sh=clamp((2.65f-p.y)*9+.25f);
 float key=clamp(dot(n,l))*(id>3?1:sh);
 float shade=.57f+.43f*clamp((sinf(8*p.y+angle*3+t)+sinf(18*p.y+angle*7+t*2)+1)*1.6f);
 V lum=add(mul(v(1,.88,.65),key*shade*1.07f),mul(jade,.045f+.41f*clamp(dot(n,v(.88,.21,-.54)))));
 V out=v(albedo.x*lum.x,albedo.y*lum.y,albedo.z*lum.z);
 out=add(out,mul(gold,(edge*.8f+gloss*(.08f+4*bell((ref.x+.89f)*19)+6*powf(clamp(dot(ref,l)),90)))*clamp(.6f-n.x)));
 out=add(out,mul(jade,(edge+.4f*gloss+2.6f*gloss*bell((ref.x-.72f)*16))*clamp(n.x+.15f)));
 if(id==18){
  float m=sqrtf(p.x*p.x+p.z*p.z);
  out=mul(v(.016,.075,.062),.38f+.55f*clamp(-p.x+.6f)+.35f*bell((m-.60f)*50));
 }
 return mul(out,clamp(.3f+3*p.y));
}
EXPORT void cup(int W,int H,int first,int end,const float *cam,const uint8_t *label,float *out){
 float t=cam[0],a=cam[1],dist=cam[2],e=cam[3],r=cam[4],f=cam[5];
 V forward=v(-sinf(a)*cosf(e),-sinf(e),-cosf(a)*cosf(e)),right=v(cosf(a),0,-sinf(a));
 V up=v(-sinf(a)*sinf(e),cosf(e),-cosf(a)*sinf(e));
 V o=add(v(cam[6],cam[7],0),mul(forward,-dist));
 for(int y=first;y<end;y++)for(int x=0;x<W;x++){
  float i=(x+.5f-W*.5f)/H,j=(H*.5f-y-.5f)/H;
  V d=unit(add(mul(forward,f),add(mul(right,i*cosf(r)-j*sinf(r)),mul(up,i*sinf(r)+j*cosf(r)))));
  float depth;V c=trace(o,d,t,cam[8],label,&depth);
  if(d.y<0&&o.y>0){
   V q=add(o,mul(d,-o.y/d.y));float radius=sqrtf(dot(q,q));
   if(depth>=-o.y/d.y&&radius>.68f&&radius<300){
    float blend=clamp((300-radius)/285);
     float wave=.04f*sinf(27*radius-9*t)*bell((radius-1-fmodf(t,4)*1.3f)*.9f)+.005f*sinf(60*radius-t*4)*bell(radius*.19f);
     V n=unit(v(wave*q.x/radius,1,wave*q.z/radius));
     V b=trace(q,add(d,mul(n,-2*dot(d,n))),t,cam[8],label,&depth);
     c=add(mul(c,1-blend),mul(add(mul(b,.45f),mul(jade,.008f)),blend));
   }
  }
  c=mul(c,cam[9]*expf(-.73f*(i*i+j*j)));
  int k=(y*W+x)*3;out[k]=c.x;out[k+1]=c.y;out[k+2]=c.z;
 }
}
