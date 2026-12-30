#include <random>
#define PAIRS_NO_MAIN
#include "broad.cpp"
#include <numeric>
#include <queue>
#include <array>
struct Option {int i=-1,d=-1,value=0;};
struct Plan{
    int merit=0,gross=0,n=0;
    vector<int> out;
    vector<Option> in;
    bool operator<(Plan const& b)const{return merit>b.merit;}
};
struct Probe:Pair {
    using Pair::Pair;
    Rows<int> cap,orig,eligible,minimum;
    Ints required,used,maxot,avail,freebed,unchanged,patients,oldot;
    vector<Option> open;
    priority_queue<Plan> plans;
    int keep=3000;
    long long roots=0,partial=0,ok=0,possible=0,plus=0,over140=0,sampled=0;
    long long tried=0,repaired=0,clear=0,relocated=0,displaced=0;
    int peak=0,best=0;
    double stage=0,deadline=0;
    // Break only at safe tree boundaries so that the previous incumbent
    // remains intact and every partial branch is undone by its caller.
    bool timed_out() const { return clock()/double(CLOCKS_PER_SEC)>=deadline; }
    bool stopped=false;
    bool expire(){return stopped=clock()/double(CLOCKS_PER_SEC)>stage;}
    void init(){
        before=cost;
        cap=time;orig.resize(D);required.resize(D);used.resize(D);maxot.resize(D);avail.resize(D);freebed.resize(D);oldot.resize(D);
        for(int i=0;i<P;++i)if(z[i].d>=0){
            int d=z[i].d;
            cap[z[i].t][d]+=p[i].minutes;
            used[d]+=p[i].minutes;
            orig[d].push_back(i);patients.push_back(i);
        }
        for(int d=0;d<D;d++){
            for(int t=0;t<T;t++){
                maxot[d]=max(maxot[d],cap[t][d]);avail[d]+=cap[t][d];
                oldot[d]+=opening*bool(surgeries[t][d]);
            }
            for(int s=0;s<S;s++)oldot[d]+=split*max(ntheatres[s][d]-1,0);
            for(int r=0;r<R;r++)freebed[d]+=roomcap[r]-beds[r][d].size();
        }
        minimum=grid(P,D,0);
        eligible.resize(D);unchanged.resize(P);
        Ints skills(H*D);
        for(int h=0;h<H*D;h++)for(int n:duty[h])skills[h]=max(skills[h],training[n]);
        for(int i=0;i<P;i++){
            auto &u=p[i];
            if(z[i].d>=0){
                bed(i,z[i],-1);
                unchanged[i]=before-cost+delay*(z[i].d-u.release)-deferred;
                bed(i,z[i],1);
            }
            for(int d=u.release;d<=u.last;d++){
                int mincost=cont*H;
                for(int h=d*H;h<min(D,d+u.length)*H;h++)mincost+=skill*max(0,u.skill[h-H*d]-skills[h]);
                minimum[i][d]=mincost;
            }
        }
    }
    int budget=600, fan=4, displace=2, moves=5;
    mt19937 rng{0};
    int passId=0;
    const json* inst;
    using Pack=vector<pair<int,Booking>>;
    long long bins=0,bin_cap=0,positive=0;
    int peakAfter=0,net=0,gate=0;
    string witness;
    bool pack(int d,const Plan& x,Pack& insert){
        // Restore the exact free minutes in each theater vacated by this plan.
        // Unaffected bookings remain untouched. Minimize opening and transfer charges.
        Ints free(T),count(T),order;Rows<int> current(S,Ints(T));
        for(int t=0;t<T;t++){free[t]=time[t][d];count[t]=surgeries[t][d];}
        for(int s=0;s<S;s++)current[s]=use[s][d];
        for(int i:x.out)if(z[i].d==d){int t=z[i].t;free[t]+=p[i].minutes;count[t]--;current[p[i].surgeon][t]--;}
        for(auto step:x.in)if(step.d==d)order.push_back(step.i);
        sort(order.begin(),order.end(),[&](int a,int b){return p[a].minutes>p[b].minutes;});
        int top=1000000,tries=5000;
        Pack win,cur;
        auto fill=[&](auto&& self,int j)->void{
            if(--tries<=0)return;
            if(j==int(order.size())){
                int paid=0;
                for(int t=0;t<T;t++)paid+=(count[t]>0)*opening;
                for(auto& row:current){
                    int n=0;for(int u:row)n+=(u>0);paid+=split*max(n-1,0);
                }
                if(paid<top){top=paid;win=cur;}return;
            }
            int i=order[j];
            for(int t=0;t<T;t++)if(free[t]>=p[i].minutes){
                free[t]-=p[i].minutes;count[t]++;current[p[i].surgeon][t]++;
                cur.push_back({i,{d,-1,t}});self(self,j+1);cur.pop_back();
                free[t]+=p[i].minutes;count[t]--;current[p[i].surgeon][t]--;
            }
        };
        fill(fill,0);
        if(top<1000000){insert.insert(insert.end(),win.begin(),win.end());return true;}
        if(accumulate(free.begin(),free.end(),0)<accumulate(order.begin(),order.end(),0,[&](int a,int i){return a+p[i].minutes;}))return false;
        return false; // freeze theaters for retained surgeries
    }
    bool fullpack(int d,const Plan& x,Pack& insert){
        Ints jobs,group(S);
        for(int i:orig[d])if(find(x.out.begin(),x.out.end(),i)==x.out.end())jobs.push_back(i);
        for(int j=0;j<x.n;j++)if(x.in[j].d==d)jobs.push_back(x.in[j].i);
        if(jobs.empty())return true;
        Ints order(T),rem(T);iota(order.begin(),order.end(),0);
        sort(order.begin(),order.end(),[&](int a,int b){return cap[a][d]>cap[b][d];});
        int sum=0;
        for(int i:jobs){group[p[i].surgeon]+=p[i].minutes;sum+=p[i].minutes;}
        sort(jobs.begin(),jobs.end(),[&](int a,int b){
            int s=p[a].surgeon,t=p[b].surgeon;
            if(group[s]!=group[t])return group[s]>group[t];
            if(s!=t)return s<t;
            return p[a].minutes>p[b].minutes;
        });
        int low=0;
        for(int total=0;total<sum;low++)total+=cap[order[low]][d];
        Ints answer(jobs.size()),now(answer);
        int value=1000000;int budget=1200;
        for(int k=low;k<=T&&cap[order[k-1]][d]>0&&opening*k<value;k++){
            for(int t=0;t<k;t++)rem[t]=cap[order[t]][d];
            int leaves=0;
            auto dfs=[&](auto&& self,int u,int paid,int seen)->void{
                if(paid>=value||budget<=0)return;
                if(u==int(jobs.size())){value=paid;answer=now;leaves++;return;}
                budget--;
                int i=jobs[u];
                if(u==0||p[i].surgeon!=p[jobs[u-1]].surgeon)seen=0;
                for(int same=!!seen;same>=0;--same){
                    for(int t=0;t<k;t++){
                        if((seen>>t&1)!=same||rem[t]<p[i].minutes)continue;
                        bool skip=false;
                        for(int h=0;h<t;h++)if(rem[h]==rem[t]&&((seen>>h)&1)==same){skip=true;break;}
                        if(skip)continue;
                        now[u]=order[t];rem[t]-=p[i].minutes;
                        self(self,u+1,paid+split*int(!same&&seen),seen|(1<<t));
                        rem[t]+=p[i].minutes;
                        if(value<=paid||budget<=0)return;
                    }
                }
            };
            dfs(dfs,0,k*opening,0);
            if(!budget){++bin_cap;break;}
        }
        bins++;
        if(value>=1000000)return false;
        for(int u=0;u<int(jobs.size());u++){
            int i=jobs[u];
            if(z[i].d!=d||z[i].t!=answer[u])insert.push_back({i,{d,-1,answer[u]}});
        }
        return true;
    }
    vector<Proposal> path;
    int remainNodes=0;
    long long polished=0,steps=0;
    int margin=-100000,saved=0;
    struct Temp {int r,s,from,to,w;};
    Rows<int> touched;
    vector<Temp> changes;
    void polish(const Plan& x, const Pack& op){
        ++polished;
        vector<Booking> backup=z;
        for(int i:x.out)if(i>=0)z[i]={};
        for(auto& q:op)z[q.first].t=q.second.t;
        for(auto& q:path)z[q.insert]=q.target;
        int original=cost;
        Ints active(D*H),stays;
        for(auto& q:path)for(int s=q.target.d*H;s<H*min(D,q.target.d+p[q.insert].length);s++)active[s]=1;
        for(int i:x.out)if(i>=0)for(int s=backup[i].d*H;s<H*min(D,backup[i].d+p[i].length);s++)active[s]=1;
        auto start=[&](int i){return i>=P?0:z[i].d;};
        if(touched.empty())touched=grid(p.size(),N,0);
        Ints marked(p.size());
        for(int s=0;s<H*D;s+=H)if(active[s]){
            for(int r=0;r<R;r++)for(int i:beds[r][s/H])if(!marked[i]){
                marked[i]=1;stays.push_back(i);
                for(int h=start(i)*H;h<H*min(D,start(i)+p[i].length);h++)touched[i][nurse[r][h]]++;
            }
        }
        auto apply=[&](Temp c){
            for(int i:beds[c.r][c.s/H]){touched[i][c.from]--;touched[i][c.to]++;}
            excess[c.from][c.s]-=c.w;excess[c.to][c.s]+=c.w;
            nurse[c.r][c.s]=c.to;
        };
        struct Edge {int w,delta;};
        vector<Edge> edges(R*N);
        for(int pass=0;pass<moves;pass++){
            for(int h=0;h<D*H;h++){
                int s=pass?D*H-1-h:h;
                if(!active[s])continue;
                int value=0;Temp a{},b{};
                for(int r=0;r<R;r++){
                    auto& row=beds[r][s/H];
                    if(row.empty())continue;
                    int from=nurse[r][s],w=0,constant=0;
                    for(int i:row){
                        int slot=s-H*start(i);
                        w+=p[i].work[slot];constant-=skill*max(0,p[i].skill[slot]-training[from])+cont*(touched[i][from]==1);
                    }
                    int leave=workload*(max(0,excess[from][s]-w)-max(0,excess[from][s]));
                    for(int to:duty[s])if(to!=from){
                        int delta=constant;
                        for(int i:row){
                            int slot=s-H*start(i);
                            delta+=skill*max(0,p[i].skill[slot]-training[to])+cont*(touched[i][to]==0);
                        }
                        edges[r*N+to]={w,delta};
                        int now=delta+leave+workload*(max(0,excess[to][s]+w)-max(0,excess[to][s]));
                        if(now<value){value=now;a={r,s,from,to,w};b={};}
                    }
                }
                // Pair exchanges can cure overload even if neither move alone is cheaper.
                for(int r=0;r<R;r++)if(!beds[r][s/H].empty()){
                    int from=nurse[r][s];
                    for(int t=0;t<r;t++)if(!beds[t][s/H].empty()){
                        int to=nurse[t][s];if(to==from)continue;
                        auto e=edges[r*N+to],f=edges[t*N+from];
                        int w=e.w-f.w;
                        int now=e.delta+f.delta+workload*(max(0,excess[from][s]-w)+max(0,excess[to][s]+w)-max(0,excess[from][s])-max(0,excess[to][s]));
                        if(now<value){value=now;a={r,s,from,to,e.w};b={t,s,to,from,f.w};}
                    }
                }
                // Let a receiving nurse hand an existing room to a third nurse.
                // Only test moves with a skill or capacity incentive.
                for(int r=0;r<R;r++)if(!beds[r][s/H].empty()){
                    int from=nurse[r][s];
                    for(int t=0;t<R;t++)if(r!=t&&!beds[t][s/H].empty()){
                        int to=nurse[t][s];if(to==from)continue;
                        auto e=edges[r*N+to];
                        if(excess[from][s]<=0&&e.delta>=0)continue;
                        int old=excess[from][s],mid=excess[to][s];
                        int cut=e.delta+workload*(max(0,old-e.w)-max(0,old)-max(0,mid));
                        for(int n:duty[s])if(n!=from&&n!=to){
                            auto f=edges[t*N+n];
                            int total=cut+f.delta+workload*(max(0,mid+e.w-f.w)+max(0,excess[n][s]+f.w)-max(0,excess[n][s]));
                            if(total<value){value=total;a={r,s,from,to,e.w};b={t,s,to,n,f.w};}
                        }
                    }
                }
                if(value<0){
                    ++steps;cost+=value;
                    changes.push_back(a);apply(a);
                    if(b.to!=b.from){changes.push_back(b);apply(b);}
                }
            }
        }
        int gain=before-cost;
        margin=max(margin,gain);saved=max(saved,original-cost);
        if(gain>best){
            best=gain;net=x.n-int(x.out.size());
            save(*inst,witness.c_str());
        }
        for(auto it=changes.rbegin();it!=changes.rend();it++){
            auto c=*it;swap(c.to,c.from);apply(c);
        }
        changes.clear();
        for(int i:stays)fill(touched[i].begin(),touched[i].end(),0);
        cost=original;z=backup;
    }
    void assign(const Plan& x,const Pack& op, Pack& jobs,int pos,bool other){
        if(remainNodes--<=0 || timed_out())return;
        if(pos==int(jobs.size())){
            polish(x,op);
            return;
        }
        auto [i,b]=jobs[pos];
        int floor=0;
        for(int k=pos+1;k<int(jobs.size());k++)floor+=minimum[jobs[k].first][jobs[k].second.d];
        int cut=before-best-floor+budget;
        vector<Proposal> choices;
        for(int r=0;r<R;r++)if(!p[i].ban[r]){
            if(timed_out())return;
            Proposal a;
            consider(cut,i,i,b.d,b.t,r,a);
            if(a.gain)choices.push_back(move(a));
        }
        if(!choices.empty())++clear;
        sort(choices.begin(),choices.end(),[](auto& a,auto& b){return a.gain>b.gain;});
        if(passId>1&&choices.size()>1)shuffle(choices.begin(),choices.end(),rng);
        int count=0;
        for(auto& a:choices){
            if(++count>fan||remainNodes<=0||timed_out())break;
            Ints orig;book(a,orig);path.push_back(a);
            assign(x,op,jobs,pos+1,other);path.pop_back();undo(a,orig);
        }
        if(!other||remainNodes<=0||int(jobs.size())>=x.n+this->displace)return;
        int offset=passId?(rng()%R):0;
        for(int part=0;part<R&&remainNodes>0;part++){int r=(part+offset)%R;if(p[i].ban[r])continue;
            Ints freed;
            auto blocked=[&](int k){
                if(k>=P||z[k].d<0||find(x.out.begin(),x.out.end(),k)!=x.out.end())return true;
                for(auto& q:jobs)if(k==q.first)return true;
                return false;
            };
            auto displace=[&](auto&& self,int start,int local)->void{
                if(remainNodes--<=0)return;
                for(int d=start;d<min(D,b.d+p[i].length);d++){
                    auto& row=beds[r][d];
                    bool mix=!row.empty()&&p[row[0]].gender!=p[i].gender;
                    if(!mix&&int(row.size())<roomcap[r])continue;
                    if(int(jobs.size())>=x.n+this->displace)return;
                    Ints all=row;
                    if(mix&&int(all.size()+jobs.size())>x.n+this->displace)return;
                    for(int k:all){
                        if(blocked(k)){if(mix)return;continue;}
                        Booking swap=z[k];
                        for(auto& q:op)if(q.first==k)swap.t=q.second.t;
                        bed(k,z[k],-1);++displaced;
                        jobs.push_back({k,swap});freed.push_back(k);
                        self(self,d,local-minimum[k][swap.d]);
                        freed.pop_back();jobs.pop_back();bed(k,z[k],1);
                        if(mix||remainNodes<=0)break;
                    }
                    return;
                }
                if(freed.empty())return;
                Proposal a;
                consider(local,i,i,b.d,b.t,r,a);
                if(a.gain){
                    Ints orig;book(a,orig);path.push_back(a);
                    assign(x,op,jobs,pos+1,true);
                    path.pop_back();undo(a,orig);
                }
            };
            displace(displace,b.d,cut);
        }
    }
    void trial(const json& rec,int rounds,int nodes){
        Plan x;set<int> days,seen;
        auto remains=remaining;
        for(auto& step:rec["changes"]){
            int i=step[0],d=step[1];
            assert(i>=0&&i<P&&seen.insert(i).second&&z[i].d!=d);
            if(z[i].d>=0){x.out.push_back(i);days.insert(z[i].d);remains[p[i].surgeon][z[i].d]+=p[i].minutes;}
            if(d>=0){
                assert(p[i].release<=d&&d<=p[i].last);days.insert(d);x.in.push_back({i,d,0});
                remains[p[i].surgeon][d]-=p[i].minutes;
            }else assert(!p[i].mandatory);
        }
        for(auto& row:remains)assert(*min_element(row.begin(),row.end())>=0);
        x.n=x.in.size();
        margin=-100000;saved=0;int ini=polished;int was=best;
        Pack op;
        for(int d:days)if(!pack(d,x,op)){
            cout<<json{{"trial",rec["id"]},{"packed",false}}.dump()<<endl;return;
        }
        for(int i:x.out)apply(i,z[i],-1);
        for(auto &q:op)if(z[q.first].d==q.second.d)operation(q.first,z[q.first],-1);
        Pack jobs;int mincost=0;
        for(auto &q:op){
            operation(q.first,q.second,1);
            if(z[q.first].d!=q.second.d){jobs.push_back(q);mincost+=minimum[q.first][q.second.d];}
        }
        assert(int(jobs.size())==x.n);
        int ceiling=before-cost-mincost;
        if(ceiling>best-budget){
            sort(jobs.begin(),jobs.end(),[&](auto& a,auto& b){return p[a.first].length>p[b.first].length;});
            for(passId=0;passId<rounds;passId++){
                if(passId==1)reverse(jobs.begin(),jobs.end());
                if(passId>1)shuffle(jobs.begin(),jobs.end(),rng);
                remainNodes=nodes;
                assign(x,op,jobs,0,true);
                if(clock()/double(CLOCKS_PER_SEC)>deadline)break;
            }
        }
        for(auto &q:op)operation(q.first,q.second,-1);
        for(auto &q:op)if(z[q.first].d==q.second.d)operation(q.first,z[q.first],1);
        for(int i:x.out)apply(i,z[i],1);
        assert(before==cost);
        cout<<json{{"trial",rec["id"]},{"packed",true},{"estimate",ceiling},{"best_margin",margin},{"polished",polished-ini},{"repaired",saved},{"gain",best},{"improved",best>was},{"cpu",clock()/double(CLOCKS_PER_SEC)}}.dump()<<endl;
    }
};
int main(int argc,char**argv){
    json a,b,options;ifstream(argv[1])>>a;ifstream(argv[2])>>b;ifstream(argv[3])>>options;
    Probe m(a,b,500);m.init();m.inst=&a;m.witness=argv[4];m.rng.seed(options["seed"].get<int>());
    m.deadline=options["cpu"];m.fan=options["fan"];m.moves=options["moves"];m.displace=options["displace"];m.budget=options["budget"];
    m.best=options.value("threshold",0);int count=0;
    for(auto& rec:options["plans"]){
        if(clock()/double(CLOCKS_PER_SEC)>m.deadline)break;
        m.trial(rec,options["rounds"],options["nodes"]);count++;
    }
    cout<<json{{"before",m.before},{"after",m.before-m.best},{"tested",count},{"placements",m.polished},{"displaced",m.displaced},{"steps",m.steps},{"bin_caps",m.bin_cap},{"cpu",clock()/double(CLOCKS_PER_SEC)}}.dump()<<endl;
}
