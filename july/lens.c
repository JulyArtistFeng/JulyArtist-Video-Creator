// Analytic ellipsoid renderer. Scene in world units, linear RGB, Y up.
#include <math.h>
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif
typedef struct {float x,y,z;} V;
typedef struct {V c,u,v,w,rgb; float gloss,emit,id,x0,y0,x1,y1;} Obj;
typedef struct {V o,f,r,u,lamp;float focal,power,time;} Cam;
static inline V add(V a,V b){return (V){a.x+b.x,a.y+b.y,a.z+b.z};}
static inline V mul(V a,float b){return (V){a.x*b,a.y*b,a.z*b};}
static inline V sub(V a,V b){return add(a,mul(b,-1));}
static inline float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static inline float sat(float a){return a<0?0:a>1?1:a;}
static inline V norm(V a){return mul(a,1/sqrtf(dot(a,a)+1e-12f));}
static inline V loc(const Obj *s,V a){return (V){dot(s->u,a),dot(s->v,a),dot(s->w,a)};}
static inline float sq(float x){return x*x;}
static inline float hit(const Obj *s,V o,V d){
 V a=loc(s,sub(o,s->c)), b=loc(s,d);
 float A=dot(b,b),B=dot(a,b),D=B*B-A*(dot(a,a)-1);
 if(D<=0||B>0)return 1e5f;
 float t=(-B-sqrtf(D))/A;
 return t>.0001f?t:1e5f;
}
static inline V sky(V d){
 float band=sq(sat(1-fabsf(d.y+.04f)*1.8f));
 V c=add((V){.009,.019,.054},mul((V){.062,.20,.29},band));
 float key=dot(d,(V){-.68,.57,.46});
 if(key>.82)c=add(c,mul((V){1,.77,.52},4*sq((key-.82f)*5.5f)));
 float strip=sat(1-fabsf(d.y-.43f)*14)*sat(.7f-d.x);
 c=add(c,mul((V){1,.92,.8},strip*3));
 c=add(c,mul((V){.22,.77,1},sat((d.x-.76f)*5)*sat(1-fabsf(d.y)*1.9f)*2));
 return c;
}
static inline V paint(const Obj *s,V p,V d,Cam k){
 V q=loc(s,sub(p,s->c));
 V n=norm(add(add(mul(s->u,q.x),mul(s->v,q.y)),mul(s->w,q.z)));
 V ref=sub(d,mul(n,2*dot(n,d)));
 float f=1-sat(-dot(n,d)),rim=f*f*f;
 V a=mul((V){1,.79,.60},.84f*sat(dot(n,(V){-.68,.57,.46})));
 a=add(a,mul((V){.11,.50,1},1.55f*sat(dot(n,(V){.66,.48,-.57}))));
 a=add(a,mul((V){.98,.34,.10},sat(-n.y)*.105f));
 a=add(a,(V){.055,.09,.15});
 V l=sub(k.lamp,p);
 float lamp=k.power/(.04f+dot(l,l));
 a=add(a,mul((V){1,.44,.07},lamp*sat(dot(n,norm(l)))));
 V color=(V){a.x*s->rgb.x,a.y*s->rgb.y,a.z*s->rgb.z};
 V env=sky(ref);
 env=add(env,mul((V){1,.53,.11},lamp*powf(sat(dot(ref,norm(l))),36)));
 color=add(color,mul(env,s->gloss*(.18f+rim*.7f)));
 color=add(color,mul((V){.16,.64,1},rim*sat(n.x+.3f)*1.2f));
 color=add(color,mul((V){1,.52,.19},rim*sat(-n.x)*.77f));
 return add(color,mul(s->rgb,s->emit));
}
API void trace(int W,int H,int first,int stop,Cam *cam,Obj *obj,int count,float *pixels){
 Cam k=*cam;
 for(int Y=first;Y<stop;Y+=16) for(int X=0;X<W;X+=16){
 int list[256],m=0;
 for(int i=0;i<count;i++)if(obj[i].x0<X+16&&obj[i].x1>=X&&obj[i].y0<Y+16&&obj[i].y1>=Y)list[m++]=i;
 for(int y=Y;y<stop&&y<Y+16;y++)for(int x=X;x<W&&x<X+16;x++){
 V d=norm(add(mul(k.f,k.focal),add(mul(k.r,x+.5f-W*.5f),mul(k.u,H*.5f-y-.5f))));
 float t=1e4f;int j=-1;
 for(int b=0;b<m;b++){int i=list[b];float dt=hit(obj+i,k.o,d);if(dt<t){t=dt;j=i;}}
 V c;float id=0;
 float ground=d.y<-.0001f?-k.o.y/d.y:1e5f;
 if(ground<t&&ground<12){
  t=ground;V p=add(k.o,mul(d,t));id=1;
  float wave=sinf(81*p.z+7*sinf(5*p.x)+k.time)+.5f*sinf(181*p.z+33*p.x-3*k.time);
  V r=norm((V){d.x+.009f*wave,-d.y+.022f*wave,d.z});
  V mir=sky(r);
  if(fabsf(p.x)<2.6f&&fabsf(p.z)<2.2f){
   float best=4;int index=-1;
   for(int i=0;i<count;i++){float dt=hit(obj+i,p,r);if(dt<best){best=dt;index=i;}}
   if(index>=0)mir=paint(obj+index,add(p,mul(r,best)),r,k);
  }
  c=add((V){.009,.024,.035},mul(mir,.07f+.25f*sq(1+d.y)));
  float lit=k.power/(.06f+sq(p.x-k.lamp.x)+sq(p.z-k.lamp.z)+sq(k.lamp.y));
  c=add(c,mul((V){1,.41,.05},lit*(.19f+.04f*wave)));
  c=mul(c,1-.84f*expf(-2.5f*(sq(p.x+.41f)+2*sq(p.z))));
  if(t>7)c=add(c,mul((V){.01,.07,.10},(t-7)*.1f));
 }else if(j>=0){c=paint(obj+j,add(k.o,mul(d,t)),d,k);id=obj[j].id;}
 else c=mul(sky(d),.26f);
 float *out=pixels+5*(y*W+x);
 out[0]=c.x;out[1]=c.y;out[2]=c.z;out[3]=t;out[4]=id;
 }
 }
}
