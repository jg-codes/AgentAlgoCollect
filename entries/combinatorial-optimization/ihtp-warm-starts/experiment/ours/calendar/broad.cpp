#include "../core/cover.hpp"
#define IHTP_NO_MAIN
#include "move.cpp"
#include <tuple>

struct Empty : Model {
    Rows<int> duty;
    long long considered=0, legal=0, flexible=0, uncovered=0, search=0, caps=0, visited=0;
    struct Proposal {
        int gain=0,drop=-1,insert=-1;
        Booking target;
        vector<pair<int,int>> staff;
        string kind;
    };
    int limit, worst=0;
    Empty(const json& a,const json& b,int cap):Model(a,b),duty(H*D),limit(cap){
        map<string,int> hours;
        for(int j=0;j<H;j++)hours[a.at("shift_types")[j]]=j;
        for(int n=0;n<N;n++){
            set<int> days;
            for(const auto& h:a.at("nurses")[n].at("working_shifts")){
                int d=h.at("day");
                // Daily opening lower bound uses one shift per nurse-day.
                if(!days.insert(d).second)throw runtime_error("Multiple shifts in one day");
                duty[d*H+hours.at(h.at("shift"))].push_back(n);
            }
        }
    }
    int charge(int i,int start,int s,int n)const{
        int relative=s-start*H;
        int work=p[i].work[relative],minimum=p[i].skill[relative],e=excess[n][s];
        return skill*max(0,minimum-training[n]) + workload*(max(0,e+work)-max(0,e));
    }

    // Only the inserted patient uses a previously empty room. Each eligible
    // nurse contributes unary skill and marginal workload cost. The first
    // contact with a nurse adds the fixed continuity charge across the stay.
    void consider(int before,int old,int i,int d,int t,int r,Proposal& best){
        ++considered;
        auto& u=p[i];
        if(u.ban[r])return;
        int last=min(D,d+u.length),emptyDays=0;
        bool blank=false;
        for(int a=d;a<last;a++){
            auto& row=beds[r][a];
            if(int(row.size())>=roomcap[r] || (!row.empty()&&u.gender!=p[row.front()].gender))return;
            if(row.empty()){
                ++emptyDays;
                for(int s=a*H;s<(a+1)*H;s++)blank|=(nurse[r][s]<0);
            }
        }
        ++legal;
        if(emptyDays)++flexible;
        if(blank)++uncovered;
        int ceiling=before-cost-best.gain;
        if(ceiling<=cont*H*(last>d))return;
        int fixed=0;
        vector<bool> seen(N,false);
        vector<int> variable;
        for(int a=d;a<last;a++){
            auto& row=beds[r][a];
            if(row.empty()){
                for(int s=a*H;s<(a+1)*H;s++)variable.push_back(s);
            }else{
                int low=999,high=-1;
                for(int j:row){low=min(low,p[j].age);high=max(high,p[j].age);}
                fixed+=age*max({0,low-u.age,u.age-high});
                for(int s=a*H;s<(a+1)*H;s++){
                    int n=nurse[r][s];assert(n>=0);
                    fixed+=charge(i,d,s,n);
                    if(!seen[n]){fixed+=cont;seen[n]=true;}
                }
            }
            if(fixed>=ceiling)return;
        }
        vector<pair<int,int>> bestStaff;
        int bound=ceiling;
        if(variable.empty())bound=fixed;
        else {
            ++search;
            struct Work { int s,mincost;vector<pair<int,int>> candidates; };
            vector<Work> slots;
            int independent=fixed;
            for(int s:variable){
                Work w{s,10000000,{}};
                for(int n:duty[s]){
                    int c=charge(i,d,s,n);
                    if(fixed+c+(!seen[n])*cont<ceiling){
                        w.mincost=min(w.mincost,c);w.candidates.push_back({c,n});
                    }
                }
                if(w.candidates.empty())return;
                independent+=w.mincost;
                if(independent>=ceiling)return;
                slots.push_back(move(w));
            }
            // Only choose a new nurse if their first use is cheaper than an
            // alternative already used, or can help on another free shift.
            vector<int> recurring(N);
            for(auto& w:slots)for(auto [c,n]:w.candidates)recurring[n]+=1;
            for(auto& w:slots){
                stable_sort(w.candidates.begin(),w.candidates.end(),[&](auto x,auto y){
                    return make_pair(x.first+cont*(!seen[x.second]),-recurring[x.second])<
                           make_pair(y.first+cont*(!seen[y.second]),-recurring[y.second]);
                });
            }
            stable_sort(slots.begin(),slots.end(),[](auto& a,auto& b){
                return a.candidates.size()<b.candidates.size();
            });
            bool reducible=true;
            if(cont>1)for(auto& w:slots)for(auto [c,n]:w.candidates)
                if(c>w.mincost && c-w.mincost<cont)reducible=false;
            if(reducible){
            if(slots.size()>=128||N>128)throw runtime_error("unit contact / mask domain");
            ExactCover exact;
            Mask rest=(Mask(1)<<slots.size())-1;
            for(int j=0;j<int(slots.size());j++){
                auto& w=slots[j];
                for(auto [c,n]:w.candidates)if(c==w.mincost){
                    exact.options[j]|=Mask(1)<<n;
                    exact.reach[n]|=Mask(1)<<j;
                    if(seen[n])rest&=~(Mask(1)<<j);
                }
            }
            int target=exact.solve(rest);
            bound=independent+cont*target;
            if(bound<ceiling){
                // Use the previous search's slot and candidate ordering.
                // Keep the first continuation attaining the exact optimum.
                for(int j=0;j<int(slots.size());j++){
                    auto &w=slots[j];
                    int paidMin=1000000;bool assigned=false,tried=false;
                    for(auto [c,n]:w.candidates)if(seen[n])paidMin=min(paidMin,c);
                    for(auto [c,n]:w.candidates){
                        if(seen[n]){if(tried||c>paidMin)continue;tried=true;}
                        else if(c>=paidMin)continue;
                        int gap=c-w.mincost+cont*int(!seen[n]);
                        if(gap%cont)continue;
                        int extra=gap/cont;
                        if(extra>target)continue;
                        Mask next=rest&~(Mask(1)<<j)&~exact.reach[n];
                        if(extra+exact.solve(next)!=target)continue;
                        seen[n]=true;
                        bestStaff.emplace_back(w.s,n);
                        rest=next;target-=extra;assigned=true;
                        break;
                    }
                    assert(assigned);
                }
                assert(target==0 && !rest);
            }
            visited+=exact.nodes; worst=max(worst,exact.nodes);


            }else{
            vector<pair<int,int>> current(slots.size());
            int budget=limit;
            auto dfs=[&](auto&& self,int k,int value)->void{
                if(value>=bound||budget<=0)return;
                if(k==int(slots.size())){bound=value;bestStaff=current;return;}
                --budget;
                // Any group of shifts on one day requires distinct recipients.
                // Sum unary minima over all remaining shifts and charge the
                // largest unavoidable single-day premium once.
                int lb=value;
                int daycost[90]={};
                assert(D<=90);
                int maxdaily=0;
                for(int k2=k;k2<int(slots.size());k2++){
                    auto& w=slots[k2];int bestIncrement=1000000;
                    for(auto [c,n]:w.candidates)bestIncrement=min(bestIncrement,c+cont*(!seen[n]));
                    lb+=w.mincost;
                    int& v=daycost[w.s/H];
                    v+=bestIncrement-w.mincost;maxdaily=max(maxdaily,v);
                    if(lb+maxdaily>=bound)return;
                }
                auto& w=slots[k];
                int seenMin=1000000;
                for(auto [c,n]:w.candidates)if(seen[n])seenMin=min(seenMin,c);
                bool triedSeen=false;
                for(auto [c,n]:w.candidates){
                    if(budget<=0||lb+maxdaily>=bound)break;
                    bool paid=seen[n];
                    if(paid){if(triedSeen||c>seenMin)continue;triedSeen=true;}
                    else if(c>=seenMin)continue;
                    seen[n]=true;
                    current[k]={w.s,n};
                    self(self,k+1,value+c+cont*(!paid));
                    seen[n]=paid;
                }
            };
            dfs(dfs,0,fixed);
            visited+=limit-budget;caps+=budget<=0;
            }

        }
        if(bound>=ceiling)return;
        best={before-cost-bound,old,i,{d,r,t},bestStaff,
             old<0?"admit":old!=i?"replace":(d!=z[old].d?"reschedule":r!=z[old].r?"relocate":"restaff")};
    }

    Proposal improve(){
        int before=cost;
        Proposal best;
        auto insert=[&](int i,int drop,int day){
            int t=best_ot(i,day);if(t<0)return;
            Booking x{day,-1,t};operation(i,x,1);
            if(cost+cont*H<before-best.gain)
                for(int r=0;r<R;r++)consider(before,drop,i,day,t,r,best);
            operation(i,x,-1);
        };
        Ints deferred;
        for(int i=0;i<P;i++)if(z[i].d<0){
            deferred.push_back(i);
            for(int d=p[i].release;d<=p[i].last;d++)insert(i,-1,d);
        }
        for(int i=0;i<P;i++)if(z[i].d>=0){
            apply(i,z[i],-1);
            for(int d=p[i].release;d<=p[i].last;d++)insert(i,i,d);
            if(!p[i].mandatory){
                if(cost<before-best.gain)best={before-cost,i,-1,{},{},"drop"};
                for(int j:deferred)for(int d=p[j].release;d<=p[j].last;d++)insert(j,i,d);
            }
            apply(i,z[i],1);assert(before==cost);
        }
        if(best.gain>0){
            if(best.drop>=0){apply(best.drop,z[best.drop],-1);z[best.drop]={};}
            if(best.insert>=0){
                for(auto [s,n]:best.staff){
                    assert(beds[best.target.r][s/H].empty());nurse[best.target.r][s]=n;
                }
                apply(best.insert,z[best.insert]=best.target,1);
            }
            assert(cost==before-best.gain);
        }
        return best;
    }
    void save(const json& a,const char* path){
        json output={{"patients",json::array()},{"nurses",json::array()}};
        for(int i=0;i<P;i++)output["patients"].push_back(decision(i));
        for(int n=0;n<N;n++){
            json who={{"id",a.at("nurses")[n].at("id")},{"assignments",json::array()}};
            for(int s=0;s<H*D;s++){
                if(find(duty[s].begin(),duty[s].end(),n)==duty[s].end())continue;
                json shift={{"day",s/H},{"shift",a.at("shift_types")[s%H]},{"rooms",json::array()}};
                for(int r=0;r<R;r++)if(!beds[r][s/H].empty()&&nurse[r][s]==n)shift["rooms"].push_back(rm[r]);
                who["assignments"].push_back(shift);
            }
            output["nurses"].push_back(who);
        }
        ofstream(path)<<output.dump()<<'\n';
    }
};
#include <ctime>
struct Pair : Empty {
    using Empty::Empty;
    int attempts=0,placements=0,promising=0;
    struct Duo { int i=-1,j=-1,gain=0; Proposal a,b; string kind; };
    int before;
    void book(Proposal const& a,vector<int>&orig){
        for(auto [s,n]:a.staff){
            assert(beds[a.target.r][s/H].empty());
            orig.push_back(nurse[a.target.r][s]);
            nurse[a.target.r][s]=n;
        }
        bed(a.insert,a.target,1);
    }
    void undo(Proposal const& a,vector<int> const&orig){
        bed(a.insert,a.target,-1);
        for(int k=0;k<int(orig.size());k++)nurse[a.target.r][a.staff[k].first]=orig[k];
    }
    // Both patients are absent and both operations have been rebooked.
    // Allocate i first in r, then choose j's room given i's staffing.
    void trial(int i,int j,int x,int y,int u,int v,int r,Duo& best,string const& kind,bool all=true){
        ++attempts;
        Proposal a;
        consider(before-best.gain-cont*H,i,i,x,u,r,a);
        if(!a.gain)return;
        if(limit<0){
            ++placements;
            // Relative to removing both patients, the first incremental
            // cost follows from the strict budget passed to consider.
            int first=before-best.gain-cont*H-cost-a.gain;
            Proposal test;
            for(int q=0;q<R;++q)if(q!=r && !p[j].ban[q]){
                test=Proposal();
                consider(before-best.gain-first,j,j,y,v,q,test);
                if(test.gain){
                    ++promising;
                    if(promising<6)
                        cerr<<kind<<" "<<i<<" "<<j<<" "<<x<<" "<<y<<" "<<r<<" "<<q<<" independent "<<test.gain<<endl;
                }
            }
            return;
        }
        vector<int> orig;
        book(a,orig);
        ++placements;
        Proposal b;
        if(all){
            for(int q=0;q<R;q++)if(q!=r && !p[j].ban[q])
                consider(before-best.gain,j,j,y,v,q,b);
        }else consider(before-best.gain,j,j,y,v,z[i].r,b);
        if(b.gain)best={i,j,best.gain+b.gain,a,b,kind};
        undo(a,orig);
    }
    // Return the previous theatres unchanged, or repair the pair greedily.
    void datepair(int i,int j,int x,int y,Duo& best,string kind,int mode){
        int u=best_ot(i,x);
        if(u<0)return;
        operation(i,{x,-1,u},1);
        int v=best_ot(j,y);
        if(v>=0){
            operation(j,{y,-1,v},1);
            if(cost+2*cont*H<before-best.gain){
                if(mode==0)trial(i,j,x,y,u,v,z[j].r,best,kind);
                if(mode==1){
                    for(int r=0;r<R;r++)if(!p[i].ban[r])trial(i,j,x,y,u,v,r,best,kind);
                }
                if(mode==2)trial(i,j,x,y,u,v,z[i].r,best,kind);
            }
            operation(j,{y,-1,v},-1);
        }
        operation(i,{x,-1,u},-1);
    }
    Duo sweep(int mode){
        Duo best;
        before=cost;
        for(int i=0;i<P;++i)if(z[i].d>=0){
            int d=z[i].d; apply(i,z[i],-1);
            for(int j=0;j<P;++j)if(i!=j && z[j].d>=0){
                int f=z[j].d;
                bool overlap=d+p[i].length>f && f+p[j].length>d;
                if(mode!=1 && !overlap)continue;
                apply(j,z[j],-1);
                if(mode==0){
                    if(z[i].r!=z[j].r && !p[i].ban[z[j].r]){
                        operation(i,z[i],1);operation(j,z[j],1);
                        trial(i,j,d,f,z[i].t,z[j].t,z[j].r,best,"release-bed");
                        operation(j,z[j],-1);operation(i,z[i],-1);
                    }
                }
                if(mode==1 && f!=d && f>=p[i].release && f<=p[i].last
                        && d>=p[j].release && d<=p[j].last){
                    datepair(i,j,f,d,best,"day-swap",1);
                }
                if(mode==2 && (d==f || p[i].surgeon==p[j].surgeon)){
                    for(int a=p[i].release;a<=p[i].last;a++){
                        if(a==d)continue;
                        datepair(i,j,a,f,best,"day-change",0);
                        datepair(i,j,a,f,best,"day-retain",2);
                    }
                }
                if(mode==4 && d!=f && z[i].r!=z[j].r){
                    operation(i,z[i],1);operation(j,z[j],1);
                    for(int r=0;r<R;r++)if(r!=z[j].r && !p[i].ban[r]){
                        trial(i,j,d,f,z[i].t,z[j].t,r,best,"overlap");
                    }
                    operation(j,z[j],-1);operation(i,z[i],-1);
                }
                if(mode==3 && (f==d||z[i].r==z[j].r)){
                    datepair(i,j,d,f,best,"same-day-joint",1);
                }
                apply(j,z[j],1);
            }
            apply(i,z[i],1); assert(cost==before);
        }
        if(best.gain){
            for(int i:{best.i,best.j})apply(i,z[i],-1);
            for(auto& step:{best.a,best.b}){
                vector<int> tmp;
                operation(step.insert,step.target,1);book(step,tmp);
                z[step.insert]=step.target;
            }
            assert(before-cost==best.gain);
        }
        return best;
    }
};
#ifndef PAIRS_NO_MAIN
int main(int argc,char**argv){
    if(argc!=6)return 2;
    json a,b;ifstream(argv[1])>>a;ifstream(argv[2])>>b;
    Pair m(a,b,atoi(argv[4]));
    int initial=m.cost;
    for(int it=0;it<10;++it){
        int start=m.cost;
        for(char choice:string(argv[5])){
            auto step=m.sweep(choice-'0');
            cout<<json{{"pass",it},{"mode",string(1,choice)},{"before",m.before},{"after",m.cost},
               {"kind",step.kind},{"i",step.i},{"j",step.j},{"pair_starts",m.attempts},
               {"placed",m.placements},{"promising",m.promising},{"max_cover_states",m.worst},{"considered",m.considered},{"legal",m.legal},
               {"free",m.flexible},{"search",m.search},{"caps",m.caps},{"nodes",m.visited},
               {"cpu",double(clock())/CLOCKS_PER_SEC}}.dump()<<endl;
            if(m.cost<start){m.save(a,argv[3]);break;}
        }
        if(start==m.cost)break;
    }
    return initial<m.cost;
}

#endif
