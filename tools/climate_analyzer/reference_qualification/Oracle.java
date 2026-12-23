package climate3;
import java.awt.Color; import java.awt.geom.*; import java.lang.reflect.*; import java.util.*; import sun.misc.Unsafe;
public class Oracle {
 static dataItem data(){dataItem d=new dataItem(0f,"test","",1,"");d.setMonth();return d;}
 public static void main(String[] args)throws Exception{
 CC.bMetric=true;CC.iMetric=1;CC.comfortChoice=0;CC.addChoice=0;designZone.setComfortChoice(0);
 for(Field f:CC.class.getFields())if(f.getName().endsWith("default")){try{Field g=CC.class.getField(f.getName().replaceFirst("default$",""));Object v=f.get(null);g.set(null,v instanceof float[]?((float[])v).clone():v);}catch(NoSuchFieldException e){}}
 CC.stationHeight=33;CC.buildingHeight=33;calculate.P=14.69595f;
 if(args.length>0){CC.comfortLowT[1]=20;CC.comfortHighT[1]=24;CC.comfortMaxWetBulb[1]=19;CC.comfortLowDewPt[1]=-3;CC.comfortHumid=80;}
 designZone.calcwRatio();
 Field uf=Unsafe.class.getDeclaredField("theUnsafe");uf.setAccessible(true);Unsafe u=(Unsafe)uf.get(null);newPsychroPlot p=(newPsychroPlot)u.allocateInstance(newPsychroPlot.class);p.Zone=new designZone[16];p.allocateZones();
 CC.comfort=data();CC.temperature=data();CC.totalHorizRad=data();CC.directNormalRad=data();CC.windSpeed=data();dataItem w=data();
 for(designZone z:p.Zone){z.setSelection(true);z.calc(); if(z.zoneOutline!=null) dump(z.zoneNumber,0,z.zoneOutline);if(z instanceof windProtectionZone)dump(z.zoneNumber,1,((windProtectionZone)z).zoneOutline2);}
 Random r=new Random(251);int[] hits=new int[16];
 for(int m=0;m<12;m++)for(int d=0;d<CC.temperature.nDays[m];d++)for(int h=0;h<24;h++){CC.temperature.setValue(m,d,h, (float)(-5+40*r.nextDouble()));w.setValue(m,d,h,(float)(.0001+.025*r.nextDouble()));CC.totalHorizRad.setValue(m,d,h,(float)(1000*r.nextDouble()));CC.directNormalRad.setValue(m,d,h,(float)(1000*r.nextDouble()));CC.windSpeed.setValue(m,d,h,(float)(15*r.nextDouble()));}
 for(int m=1;m<=12;m++)for(int d=1;d<=CC.temperature.nDays[m-1];d++)for(int h=1;h<=24;h++){float t=CC.temperature.getValue(m-1,d-1,h-1),x=w.getValue(m-1,d-1,h-1);StringBuilder b=new StringBuilder();for(designZone z:p.Zone){boolean yes=z instanceof HTMZone?z.countPoints(m,d,h,t,x,CC.temperature,w,p.Zone[0]):z instanceof natVentZone?z.countPoints(m,d,h,t,x,CC.windSpeed):z.countPoints(m,d,h,t,x);if(yes)hits[z.zoneNumber-1]++;b.append(yes?'1':'0');}System.out.printf(Locale.ROOT,"H,%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g,%s%n",m,d,h,t,x,CC.totalHorizRad.getValue(m-1,d-1,h-1),CC.directNormalRad.getValue(m-1,d-1,h-1),CC.windSpeed.getValue(m-1,d-1,h-1),b);}
 System.out.println("COUNTS,"+Arrays.toString(hits));
 }
 static void dump(int z,int part,GeneralPath p){if(p==null)return;PathIterator it=p.getPathIterator(null);float[] a=new float[6];while(!it.isDone()){int type=it.currentSegment(a);System.out.printf(Locale.ROOT,"P,%d,%d,%d,%.9g,%.9g%n",z,part,type,a[0],a[1]);it.next();}}
}
