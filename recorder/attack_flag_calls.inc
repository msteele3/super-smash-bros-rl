// Both registered game callbacks leave their L2C agent in x20 and the getter result in w0.
struct AttackFlagRecord {
    void* accessor;
    unsigned id;
    AttackFlagCall call;
};
AttackFlagRecord attack_flag_records[128];
bool attack_flag_lock;

__attribute__((always_inline)) inline void capture_attack_flag(InlineState* ctx, unsigned flag,
                                                               unsigned site) {
    auto agent = reinterpret_cast<void*>(ctx->gpr[20]);
    auto a = at<void*>(agent, 0x40);
    auto id = at<unsigned>(a, 8);
    unsigned slot = id >> 16;
    if (slot >= 128)
        return;
    while (__atomic_test_and_set(&attack_flag_lock, __ATOMIC_ACQUIRE)) {
    }
    auto& rec = attack_flag_records[slot];
    auto n = __atomic_load_n(&begin_count, __ATOMIC_RELAXED);
    volatile auto& call = rec.call;
    unsigned count =
        rec.accessor == a && rec.id == id && call.update == n && call.site == site ? call.count + 1 : 1;
    rec.accessor = a;
    rec.id = id;
    call.work_id = flag;
    call.site = site;
    call.returned = ctx->gpr[0] & 1;
    call.count = count;
    call.update = n;
    call.completed_passes = __atomic_load_n(&collision_count, __ATOMIC_RELAXED);
    call.completed_ends = __atomic_load_n(&frame, __ATOMIC_RELAXED);
    __atomic_clear(&attack_flag_lock, __ATOMIC_RELEASE);
}
void fox_landing_flag_result(InlineState* ctx) {
    capture_attack_flag(ctx, 0x2100000f, 0x98f9c);
}
void ink_finisher_flag_result(InlineState* ctx) {
    capture_attack_flag(ctx, 0x200000ce, 0x95254);
}

void read_attack_flag(Object& o, void* a) {
    unsigned slot = o.id >> 16;
    if (slot >= 128)
        return;
    while (__atomic_test_and_set(&attack_flag_lock, __ATOMIC_ACQUIRE)) {
    }
    const auto& rec = attack_flag_records[slot];
    if (rec.accessor == a && rec.id == o.id && rec.call.update == header.object_begins &&
        ((o.kind == 7 && rec.call.work_id == 0x2100000f) ||
         (o.kind == 65 && rec.call.work_id == 0x200000ce)))
        o.attack_flag_call = rec.call;
    __atomic_clear(&attack_flag_lock, __ATOMIC_RELEASE);
}

void attack_module_loaded(const ModuleInfo& info) {
    bool fox = info.length == 3 && !__builtin_memcmp(info.name, "fox", 3);
    if (!fox && !(info.length == 7 && !__builtin_memcmp(info.name, "inkling", 7)))
        return;
    if (!info.module || !info.module->object)
        return;
    auto base = at<unsigned long>(info.module->object, 0x20);
    static constexpr unsigned char ids[][16] = {
        {0x3e, 0x75, 0x5f, 0x4c, 0x4d, 0x56, 0xa4, 0xe8, 0x1c, 0x07, 0x2a, 0x3e, 0x39, 0x7c, 0x67, 0x6b},
        {0x17, 0xb7, 0x83, 0x03, 0xe2, 0x03, 0xc6, 0xe3, 0xff, 0x5c, 0x77, 0xe9, 0x79, 0x39, 0xce,
         0x6f}};
    auto site = fox ? 0x98f9c : 0x95254;
    if (base && at<unsigned>((void*)base, 0x10) == 0x304f524e &&
        at<unsigned>((void*)base, 0x28) == (fox ? 0x135000u : 0x165000u) &&
        !__builtin_memcmp((void*)(base + 0x40), ids[!fox], 16) &&
        at<unsigned>((void*)base, site - 4) == 0xd63f0100 &&
        at<unsigned>((void*)base, site) == 0x12000001 &&
        __atomic_exchange_n(attack_module_bases + !fox, base, __ATOMIC_ACQ_REL) != base)
        A64InlineHook((void*)(base + site),
                      reinterpret_cast<void*>(fox ? fox_landing_flag_result : ink_finisher_flag_result));
}
