// IHTP warm-start adapter to the SDU-IMADA competition submission, 2026-12-30.
// This file replaces the original main(), preserving upstream run1..run4.
// See README.md, pins.json and upstream/LICENSE for attribution.
namespace {
std::set<std::string> fixed_out;
int fixed_cost=0;
double stop_cpu, factor, search_start, first_gain=-1;
int best_cost, branch, winning_branch=0, gains=0;
SolutionData* champion = nullptr;

double cpu() {
    timespec t{};
    if (clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t)) throw std::runtime_error("CPU clock");
    return double(t.tv_sec)+1e-9*t.tv_nsec;
}
auto virtual_cpu(){
    return std::chrono::duration<double>((cpu()-search_start)*factor);
}
void observe(Solution& s) {
    if (s.evaluation.values.at(0) || s.evaluation.values.at(1) >= best_cost) return;
    double when=cpu();
    if (when > stop_cpu) return;
    *champion=s.sd; // only the decision variables, independent of lazy caches
    best_cost=s.evaluation.values.at(1);
    winning_branch=branch;
    ++gains;
    if (first_gain < 0) first_gain=when;
    std::cout << "SDU_IMPROVE " << branch << " " << (best_cost+fixed_cost) << " " << when << "\n";
}
void require(bool ok, const std::string& msg) {
    if (!ok) throw std::runtime_error(msg);
}
template<class T> auto index_ids(const T& xs) {
    std::map<std::string,int> out;
    for (int i=0;i<int(xs.size());i++) require(out.emplace(xs[i].id,i).second, "duplicate ID");
    return out;
}
SolutionData load_start(const Problem& p,const char *path,int& filled) {
    std::ifstream input(path);
    auto j=json::parse(input);
    auto pat=index_ids(p.patients), rms=index_ids(p.rooms), ots=index_ids(p.operating_theaters), nrs=index_ids(p.nurses);
    std::map<std::string,int> shifts;
    for(int k=0;k<p.num_shift_types;k++) shifts.emplace(p.shift_types[k],k);
    std::unordered_set<int> ids,seen;
    std::vector<int> days(pat.size(),-1),rooms(days),theaters(days);
    std::vector<int> nurses(rms.size()*p.days*p.num_shift_types,-1);
    std::vector<bool> occupied(rms.size()*p.days);
    for(const auto& a:p.occupants) for(int d=0;d<std::min(a.length_of_stay,p.days);++d)
        occupied.at(a.room_index*p.days+d)=true;
    for(const auto& x:j.at("patients")) {
        if (fixed_out.count(x.at("id").get<std::string>())) {
            require(x.at("admission_day")=="none","fixed omission assigned");
            continue;
        }
        int i=pat.at(x.at("id").get<std::string>());
        require(seen.insert(i).second,"duplicate patient");
        if(x.at("admission_day")=="none") continue;
        days[i]=x.at("admission_day").get<int>();
        rooms[i]=rms.at(x.at("room").get<std::string>());
        theaters[i]=ots.at(x.at("operating_theater").get<std::string>());
        require(days[i]>=0 && days[i]<p.days,"bad admission day");
        int idx=(rooms[i]*p.days+days[i])*int(ots.size())+theaters[i];
        require(p.patient_allowed_value_idxs_set[i].count(idx),"disallowed starting assignment");
        ids.insert(i);
        for(int d=days[i];d<std::min(days[i]+p.patients[i].length_of_stay,p.days);++d)
            occupied.at(rooms[i]*p.days+d)=true;
    }
    for(int i=0;i<int(pat.size());++i) require(!p.patients[i].mandatory || ids.count(i),"unscheduled mandatory patient");
    for(const auto& x:j.at("nurses")) {
        int n=nrs.at(x.at("id").get<std::string>());
        for(const auto& a:x.at("assignments")) {
            int d=a.at("day").get<int>(),k=shifts.at(a.at("shift").get<std::string>());
            const auto &on=p.day_shift_nurse_ids.at(d).at(k);
            require(std::find(on.begin(),on.end(),n)!=on.end(),"off-duty assignment");
            for(const auto& v:a.at("rooms")) {
                int r=rms.at(v.get<std::string>());
                auto& slot=nurses.at((r*p.days+d)*p.num_shift_types+k);
                require(slot<0,"duplicate room-shift");
                slot=n;
            }
        }
    }
    // SDU has a total nurse function even for unoccupied rooms. If the file
    // omits such a cell, assign the first on-duty nurse without touching care.
    for(int i=0;i<int(nurses.size());i++) if(nurses[i]<0) {
        int rd=i/p.num_shift_types;
        require(!occupied.at(rd),"missing staff in occupied room");
        const auto& duty=p.day_shift_nurse_ids.at(rd%p.days).at(i%p.num_shift_types);
        require(!duty.empty(),"no nurse on duty");
        nurses[i]=*std::min_element(duty.begin(),duty.end());
        ++filled;
    }
    return SolutionData(p,ids,days,rooms,theaters,nurses);
}
EvalElemSoftConstraints soft(const Problem& p) {
    const auto& w=p.weights;
    return EvalElemSoftConstraints(p,w.at("open_operating_theater"),w.at("room_mixed_age"),
        w.at("patient_delay"),w.at("unscheduled_optional"),w.at("surgeon_transfer"),
        w.at("room_nurse_skill"),w.at("continuity_of_care"),w.at("nurse_eccessive_workload"));
}
void save(SolutionData& sd,const char* path) {
    std::string tmp=std::string(path)+".part";
    sd.write_to_file(tmp);
    require(std::filesystem::is_regular_file(tmp) && std::filesystem::file_size(tmp)>0,"no output");
    std::filesystem::rename(tmp,path);
}
}
int main(int argc,char** argv) try {
    require(argc==6,"usage: ./sdu-run instance.json start.json result.json seed seconds");
    uint64_t seed=std::stoull(argv[4]);
    double budget=std::stod(argv[5]);
    require(std::isfinite(budget) && budget>0,"invalid CPU budget");
    stop_cpu=budget*.97;
    std::mt19937 gen(uint32_t(seed ^ (seed>>32)));
    auto p=Problem::from_textio(argv[1],gen);
    fixed_cost=int(fixed_out.size())*p.weights.at("unscheduled_optional");
    int filled=0;
    auto initial=load_start(p,argv[2],filled);
    if(auto path=std::getenv("SDU_ROUNDTRIP")) save(initial,path);
    auto best=initial;
    champion=&best;
    EvalElemHardConstraints hard(p);
    require(hard.get_objective(best,false)==0,"infeasible start");
    int initial_cost=soft(p).get_objective(best,false);
    best_cost=initial_cost;
    auto funcs=std::array{run1,run2,run3,run4};
    double setup=cpu();
    std::cout<<std::setprecision(10)<<"SDU_START "<<(initial_cost+fixed_cost)<<" "<<setup<<" "<<filled<<"\n";
    if(std::getenv("SDU_LOAD_ONLY")) {
        save(initial,argv[3]);
        std::cout << json{{"start",initial_cost+fixed_cost},{"fixed_out",fixed_out},{"load_only",true}}.dump()<<std::endl;
        return 0;
    }
    require(stop_cpu>setup,"setup exhausted CPU allowance");
    for(int i=0;i<4;i++) {
        branch=i+1;
        std::seed_seq stream{uint32_t(seed),uint32_t(seed>>32),uint32_t(branch)};
        std::mt19937 rng(stream);
        auto sd=initial;
        Solution s(p,sd);
        auto scoring=soft(p);
        s.eval_elems.push_back(std::make_unique<EvalElemHardConstraints>(p));
        s.eval_elems.push_back(std::make_unique<EvalElemSoftConstraints>(scoring));
        s.evaluation=s.get_objective(false);
        require(s.evaluation.values==std::vector<int>{0,initial_cost},"inconsistent initial costs");
        search_start=cpu();
        double remaining=(stop_cpu-search_start)/(4-i);
        require(remaining>0,"CPU budget exhausted before all searches");
        factor=double(RUNTIME_ALG1+RUNTIME_ALG2)/remaining;
        funcs[i](p,s,rng,hard,scoring,0);
        auto v=s.get_objective(false);
        require(v==s.evaluation,"incremental score disagrees with full rescore");
        std::cout<<"SDU_END "<<branch<<" "<<v.values[0]<<" "<<(v.values[1]+fixed_cost)<<" "<<cpu()<<"\n";
    }
    require(hard.get_objective(best,false)==0 && soft(p).get_objective(best,false)==best_cost,"best full score mismatch");
    save(best,argv[3]);
    double used=cpu();
    std::cout<<json{{"start",initial_cost+fixed_cost},{"cost",best_cost+fixed_cost},{"fixed_out",fixed_out},{"winner",winning_branch},{"improvements",gains},
                    {"first_cpu",first_gain<0?json(nullptr):json(first_gain)},{"used_cpu",used},
                    {"budget",budget},{"empty_cells_completed",filled}}.dump()<<std::endl;
    require(used<=budget,"process CPU overrun");
    return 0;
} catch(const std::exception& e) {
    std::cerr<<"SDU_ERROR "<<e.what()<<"\n";
    return 2;
}
