// Immediately after the common aerial-motion selector reads ControlModule::get_attack_air_kind.
struct AerialChoiceRecord {
    void* accessor;
    unsigned id;
    AerialChoice choice;
};
AerialChoiceRecord aerial_choices[128];
bool aerial_choice_lock;
void aerial_choice_returned(InlineState* ctx) {
    auto agent = reinterpret_cast<void*>(ctx->gpr[20]);
    auto a = at<void*>(agent, 0x40);
    auto id = at<unsigned>(a, 8);
    auto slot = id >> 16;
    if (slot >= 128)
        return;
    auto update = __atomic_load_n(&begin_count, __ATOMIC_RELAXED);
    while (__atomic_test_and_set(&aerial_choice_lock, __ATOMIC_ACQUIRE)) {
    }
    auto& rec = aerial_choices[slot];
    volatile auto& choice = rec.choice;
    choice.count = (rec.accessor == a && rec.id == id && choice.update == update) ? choice.count + 1 : 1;
    rec.id = id;
    rec.accessor = a;
    choice.kind = static_cast<int>(ctx->gpr[0]);
    choice.update = update;
    choice.completed_passes = __atomic_load_n(&collision_count, __ATOMIC_RELAXED);
    choice.completed_ends = __atomic_load_n(&frame, __ATOMIC_RELAXED);
    __atomic_clear(&aerial_choice_lock, __ATOMIC_RELEASE);
}
void read_aerial_choice(Object& o, void* a) {
    auto slot = o.id >> 16;
    if (slot >= 128)
        return;
    while (__atomic_test_and_set(&aerial_choice_lock, __ATOMIC_ACQUIRE)) {
    }
    const auto& rec = aerial_choices[slot];
    if (rec.accessor == a && rec.id == o.id && rec.choice.update == header.object_begins)
        o.aerial_choice = rec.choice;
    __atomic_clear(&aerial_choice_lock, __ATOMIC_RELEASE);
}
void install_aerial_choice(unsigned long base) {
    if (at<unsigned>((void*)base, 0x7bf3c) == 0xd63f0100 &&
        at<unsigned>((void*)base, 0x7bf40) == 0x2a0003e1)
        A64InlineHook((void*)(base + 0x7bf40), reinterpret_cast<void*>(aerial_choice_returned));
}
