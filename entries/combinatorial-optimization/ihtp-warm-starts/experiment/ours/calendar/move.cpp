// IHTP fixed-roster admission repair. Included by broad.cpp.
#include "json.hpp"
#include <algorithm>
#include <cassert>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <vector>
using namespace std;
using json = nlohmann::json;
using Ints = vector<int>;
template <typename T> using Rows = vector<vector<T>>;
template <typename T> Rows<T> grid(int a,int b,T x) {return Rows<T>(a,vector<T>(b,x));}
struct Patient {
    string id, gender;
    int age, length, release, last, minutes, surgeon;
    bool mandatory;
    Ints ban, work, skill;
};
struct Booking { int d=-1, r=-1, t=-1; };
struct Move { int gain=0, i=-1, j=-1; Booking x,y; string kind; };
struct Model {
    int D,H,R,T,S,N,P;
    int age, skill, cont, workload, opening, split, delay, deferred;
    Ints roomcap, training, stamp;
    int token=0, cost=0;
    vector<string> rm, ot;
    vector<Booking> z;
    vector<Patient> p;
    Rows<int> nurse, excess, remaining, time, surgeries, ntheatres;
    Rows<Ints> beds, use;
    Model(const json& a,const json& b) {
        D=a.at("days"); H=a.at("shift_types").size(); R=a.at("rooms").size();
        T=a.at("operating_theaters").size(); S=a.at("surgeons").size();
        N=a.at("nurses").size(); P=a.at("patients").size();
        const auto& w=a.at("weights");
        age=w.at("room_mixed_age"); skill=w.at("room_nurse_skill");
        cont=w.at("continuity_of_care"); workload=w.at("nurse_eccessive_workload");
        opening=w.at("open_operating_theater"); split=w.at("surgeon_transfer");
        delay=w.at("patient_delay"); deferred=w.at("unscheduled_optional");
        map<string,int> room_id,theatre_id,surg_id,nurse_id,pat_id,ages,shift;
        for(auto& v:a.at("age_groups")) ages[v]=ages.size();
        for(auto& v:a.at("shift_types")) shift[v]=shift.size();
        for(auto& r:a.at("rooms")){
            room_id[r.at("id")]=rm.size(); rm.push_back(r.at("id")); roomcap.push_back(r.at("capacity"));
        }
        for(auto& t:a.at("operating_theaters")){
            theatre_id[t.at("id")]=ot.size();ot.push_back(t.at("id")); time.push_back(t.at("availability"));
        }
        for(auto& s:a.at("surgeons")){
            surg_id[s.at("id")]=remaining.size();remaining.push_back(s.at("max_surgery_time"));
        }
        auto slot=[&](const json& v){return H*v.at("day").get<int>()+shift.at(v.at("shift"));};
        stamp.resize(N);
        nurse=grid(R,H*D,-1);excess=grid(N,H*D,0);
        beds=grid(R,D,Ints{}); surgeries=grid(T,D,0); ntheatres=grid(S,D,0); use=grid(S,D,Ints(T));
        for(auto& n:a.at("nurses")){
            int j=training.size();nurse_id[n.at("id")]=j; training.push_back(n.at("skill_level"));
            for(auto& h:n.at("working_shifts")) excess[j][slot(h)]=-h.at("max_load").get<int>();
        }
        for(auto& n:b.at("nurses")) for(auto& h:n.at("assignments")) for(auto& r:h.at("rooms")){
            int& who=nurse[room_id.at(r)][slot(h)];
            if(who>=0) throw runtime_error("duplicate nurse assignment");
            who=nurse_id.at(n.at("id"));
        }
        for(auto key:{"patients","occupants"}) for(const auto& v:a.at(key)){
            int id=p.size();
            Patient u;
            u.id=v.at("id"); pat_id[u.id]=id;
            u.gender=v.at("gender");u.age=ages.at(v.at("age_group"));u.length=v.at("length_of_stay");
            u.work=v.at("workload_produced").get<Ints>();u.skill=v.at("skill_level_required").get<Ints>();
            u.ban.assign(R,0);
            if(id<P){
                u.release=v.at("surgery_release_day");u.last=v.value("surgery_due_day",D-1);
                u.minutes=v.at("surgery_duration");u.surgeon=surg_id.at(v.at("surgeon_id"));
                u.mandatory=v.at("mandatory");if(!u.mandatory) u.last=D-1;
                for(auto& r:v.at("incompatible_room_ids")) u.ban[room_id.at(r)]=1;
                cost+=deferred;
            }else{
                u.release=0;u.last=0;u.minutes=0;u.surgeon=-1;u.mandatory=true;
            }
            p.push_back(u);
            if(id>=P) bed(id,{0,room_id.at(v.at("room_id")),-1},1);
        }
        z.resize(P);
        for(auto& q:b.at("patients")) if(q.at("admission_day").is_number_integer()){
            int i=pat_id.at(q.at("id"));
            Booking x={q.at("admission_day"),room_id.at(q.at("room")),theatre_id.at(q.at("operating_theater"))};
            z[i]=x;apply(i,x,1);
        }
    }
    int spread(const Ints& list){
        if(list.empty())return 0;
        int a=100000,b=-1;
        for(int i:list) {a=min(a,p[i].age);b=max(b,p[i].age);}
        return (b-a)*age;
    }
    bool fits(int i,int d,int r){
        const auto& u=p[i];
        if(u.ban[r])return false;
        int last=min(D,d+u.length);
        for(int day=d;day<last;day++){
            auto& row=beds[r][day];
            if((int)row.size()>=roomcap[r] || (!row.empty()&&u.gender!=p[row[0]].gender))return false;
            for(int s=day*H;s<(day+1)*H;s++) if(nurse[r][s]<0)return false;
        }
        return true;
    }
    void bed(int i,Booking x,int sign){
        const auto& u=p[i];int end=min(D,x.d+u.length);
        ++token;
        for(int d=x.d;d<end;d++){
            auto& row=beds[x.r][d];
            cost-=spread(row);
            if(sign==1)row.push_back(i);
            else {auto it=find(row.begin(),row.end(),i);assert(it!=row.end());row.erase(it);}
            cost+=spread(row);
            for(int s=d*H;s<(d+1)*H;s++){
                int rel=s-x.d*H,n=nurse[x.r][s];assert(n>=0);
                if(stamp[n]!=token){cost+=sign*cont;stamp[n]=token;}
                cost+=sign*skill*max(0,u.skill[rel]-training[n]);
                int& v=excess[n][s];
                int old=v;v+=sign*u.work[rel];cost+=workload*(max(0,v)-max(0,old));
            }
        }
    }
    void operation(int i,Booking x,int sign){
        const auto& u=p[i];int d=x.d,s=u.surgeon,t=x.t;
        cost+=sign*(delay*(d-u.release)-deferred);
        remaining[s][d]-=sign*u.minutes;time[t][d]-=sign*u.minutes;
        int& k=surgeries[t][d];k+=sign;
        if(k==(sign==1))cost+=sign*opening;
        int& c=use[s][d][t];c+=sign;
        if(c==(sign==1)){
            int& a=ntheatres[s][d];a+=sign;
            if(a>(sign==1))cost+=sign*split;
        }
    }
    void apply(int i,Booking x,int sign){
        if(x.d<0)return;
        operation(i,x,sign);bed(i,x,sign);
    }
    int best_ot(int i,int d){
        auto& u=p[i];
        if(d<u.release || d>u.last || remaining[u.surgeon][d]<u.minutes)return -1;
        int best=100000000,k=-1;
        for(int t=0;t<T;t++) if(time[t][d]>=u.minutes){
            int inc=opening*(surgeries[t][d]==0) + split*(ntheatres[u.surgeon][d]>0&&use[u.surgeon][d][t]==0);
            if(inc<best){best=inc;k=t;}
        }
        return k;
    }
    Move improve(){
        Move m;int start=cost;Ints deferred_ids;
        for(int i=0;i<P;i++) if(z[i].d<0)deferred_ids.push_back(i);
        auto try_insert=[&](int i,int old,int d,const string& kind){
            int t=best_ot(i,d);
            if(t<0)return;
            Booking x={d,-1,t};operation(i,x,1);
            if(cost + cont < start - m.gain)
            for(int r=0;r<R;r++)if(fits(i,d,r)){
                x.r=r;bed(i,x,1);
                if(start-cost>m.gain)m={start-cost,i,old==i?-1:old,x,{},kind};
                bed(i,x,-1);
            }
            operation(i,x,-1);
        };
        for(int j:deferred_ids)for(int d=p[j].release;d<D;d++)try_insert(j,-1,d,"add");
        for(int i=0;i<P;i++)if(z[i].d>=0){
            apply(i,z[i],-1);
            for(int d=p[i].release;d<=p[i].last;d++)try_insert(i,i,d,"move");
            if(!p[i].mandatory){
                if(start-cost>m.gain)m={start-cost,i,-1,{},{}, "drop"};
                for(int j:deferred_ids)try_insert(j,i,z[i].d,"replace");
            }
            apply(i,z[i],1);assert(start==cost);
        }
        for(int i=0;i<P;i++)if(z[i].d>=0){
            int a=z[i].d;apply(i,z[i],-1);
            for(int j=i+1;j<P;j++)if(z[j].d>=0){
                int b=z[j].d;
                if(b<p[i].release||b>p[i].last||a<p[j].release||a>p[j].last)continue;
                if(a!=b&&p[i].minutes>remaining[p[i].surgeon][b]+(p[i].surgeon==p[j].surgeon?p[j].minutes:0))continue;
                if(a==b&&z[i].r==z[j].r)continue;
                apply(j,z[j],-1);
                int t=a==b?z[i].t:best_ot(i,b);
                int v=a==b?z[j].t:best_ot(j,a);
                if(t>=0&&v>=0){
                    for(int flip=0;flip<(a==b?1:2);flip++){
                        Booking x={b,flip?z[i].r:z[j].r,t},y={a,flip?z[j].r:z[i].r,v};
                        if(!fits(i,x.d,x.r))continue;
                        apply(i,x,1);
                        if(fits(j,y.d,y.r)){
                            apply(j,y,1);
                            if(start-cost>m.gain)m={start-cost,i,j,x,y,a==b?"bed_swap":"day_swap"};
                            apply(j,y,-1);
                        }
                        apply(i,x,-1);
                    }
                }
                apply(j,z[j],1);
            }
            apply(i,z[i],1);assert(start==cost);
        }
        // A patient can take a bed made available by a different admission day.
        for(int i=0;i<P;i++)if(z[i].d>=0){
            Booking x=z[i];int a=x.d;
            bed(i,z[i],-1);
            for(int j=0;j<P;j++)if(z[j].d>=0&&z[i].r!=z[j].r){
                int b=z[j].d;
                if(a+p[i].length<=b || b+p[j].length<=a || p[i].ban[z[j].r])continue;
                x.r=z[j].r;
                if(fits(i,a,x.r)) continue;
                bed(j,z[j],-1);
                if(fits(i,a,x.r)){
                    bed(i,x,1);
                    Booking y=z[j];
                    if(cost+cont<start-m.gain)
                    for(int r=0;r<R;r++)if(r!=x.r&&fits(j,b,r)){
                        y.r=r;
                        bed(j,y,1);
                        if(start-cost>m.gain)m={start-cost,i,j,x,y,"displace"};
                        bed(j,y,-1);
                    }
                    bed(i,x,-1);
                }
                bed(j,z[j],1);
            }
            bed(i,z[i],1);assert(start==cost);
        }
        if(m.gain>0){
            apply(m.i,z[m.i],-1);if(m.j>=0)apply(m.j,z[m.j],-1);
            apply(m.i,z[m.i]=m.x,1);if(m.j>=0)apply(m.j,z[m.j]=m.y,1);
            assert(start-cost==m.gain);
        }
        return m;
    }
    json decision(int i){
        Booking x=z[i];
        if(x.d<0)return json{{"id",p[i].id},{"admission_day","none"}};
        return json{{"id",p[i].id},{"admission_day",x.d},{"room",rm[x.r]},{"operating_theater",ot[x.t]}};
    }
};
#ifndef IHTP_NO_MAIN
int main(int argc,char** argv){
    if(argc!=4){cerr<<"move instance.json start.json result.json\n";return 1;}
    json a,b;ifstream(argv[1])>>a;ifstream(argv[2])>>b;
    Model M(a,b);json summary={{"before",M.cost},{"moves",json::array()}};
    for(int k=0;k<20;k++){
        Move m=M.improve();
        if(m.gain<=0)break;
        summary["moves"].push_back({{"gain",m.gain},{"kind",m.kind},{"i",M.decision(m.i)},{"j",m.j<0?json(nullptr):M.decision(m.j)}});
    }
    summary["after"]=M.cost;cout<<summary.dump()<<"\n";
    b["patients"]=json::array();for(int i=0;i<M.P;i++)b["patients"].push_back(M.decision(i));
    ofstream(argv[3])<<b.dump()<<'\n';
}
#endif
