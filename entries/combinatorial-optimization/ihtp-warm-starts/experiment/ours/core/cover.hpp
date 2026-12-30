#include <unordered_map>
#include <cassert>
#include <algorithm>
#include <stdexcept>
using namespace std;
// Unit contact charge. A nonminimal assignment pays at least the charge
// to introduce a cheapest available nurse for that shift instead.
using Mask = unsigned __int128;
inline int bit(Mask a){
    auto lo=static_cast<unsigned long long>(a);
    return lo?__builtin_ctzll(lo):64+__builtin_ctzll(static_cast<unsigned long long>(a>>64));
}
inline int size_mask(Mask a){return __builtin_popcountll((unsigned long long)a)+__builtin_popcountll((unsigned long long)(a>>64));}
struct MaskHash {
    size_t operator()(Mask a)const{return size_t(a)^((size_t(a>>64))*0x9e3779b97f4a7c15ULL);}
};
struct ExactCover {
    Mask reach[128]={}, options[128]={}; // nurse->shifts, shift->nurses
    unordered_map<Mask,int,MaskHash> cache;
    int nodes=0;
    int solve(Mask rest){
        if(!rest)return 0;
        auto found=cache.find(rest);
        if(found!=cache.end())return found->second;
        ++nodes;
        if(nodes>500000)throw runtime_error("set cover node guard");
        // Lower bound from disjoint candidate sets. Pick a constrained
        // shift to branch on. Every cover uses a nurse for that shift.
        int lower=0,q=-1,fewest=129;
        Mask used=0;
        for(Mask a=rest;a;a&=a-1){
            int s=bit(a),n=size_mask(options[s]);
            if(n<fewest){fewest=n;q=s;}
            if((used&options[s])==0){used|=options[s];++lower;}
        }
        assert(q>=0&&fewest>0);
        // Keep inclusion-maximal coverage patterns, one representative
        // per pattern. All openings have exactly the same unit price.
        Mask frontier[128];
        int len=0;
        for(Mask c=options[q];c;c&=c-1){
            Mask candidate=rest&reach[bit(c)];
            bool skip=false;
            for(int j=0;j<len;){
                if(!(candidate&~frontier[j])){skip=true;break;}
                if(!(frontier[j]&~candidate))frontier[j]=frontier[--len];
                else ++j;
            }
            if(!skip)frontier[len++]=candidate;
        }
        // Try the largest cover first, often meeting the packing bound.
        int top=0,upper=129;
        for(int i=1;i<len;++i)if(size_mask(frontier[i])>size_mask(frontier[top]))top=i;
        swap(frontier[0],frontier[top]);
        for(int i=0;i<len && upper>lower;++i)
            upper=min(upper,1+solve(rest&~frontier[i]));
        return cache[rest]=upper;
    }
};
