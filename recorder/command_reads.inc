// At this instruction the command processor has loaded held, triggered and released.
struct FighterReadRecord {
    void* accessor;
    unsigned id;
    CommandReadHistory history;
};
FighterReadRecord command_read_records[128];
bool command_read_lock, command_read_installed;
void fighter_command_read(InlineState* ctx) {
    auto control = reinterpret_cast<void*>(ctx->gpr[20]);
    auto accessor = at<void*>(control, 8);
    auto id = at<unsigned>(accessor, 8);
    auto slot = id >> 16;
    if (slot >= 128)
        return;
    auto input = reinterpret_cast<void*>(ctx->gpr[8]);
    while (__atomic_test_and_set(&command_read_lock, __ATOMIC_ACQUIRE)) {
    }
    auto& record = command_read_records[slot];
    if (record.accessor != accessor || record.id != id)
        record.history.total = 0;
    record.accessor = accessor;
    record.id = id;
    auto& history = record.history;
    volatile auto& event = history.events[history.total++ % 4];
    event.begins = __atomic_load_n(&begin_count, __ATOMIC_RELAXED);
    event.passes = __atomic_load_n(&collision_count, __ATOMIC_RELAXED);
    event.ends = __atomic_load_n(&frame, __ATOMIC_RELAXED);
    event.held = ctx->gpr[28];
    event.triggered = ctx->gpr[19];
    event.released = ctx->gpr[25];
    event.previous = at<unsigned>(input, 0x80);
    event.x = at<unsigned>(input, 0x10);
    event.y = at<unsigned>(input, 0x14);
    event.reverse = at<unsigned>(control, 0x120);
    event.mode = ctx->gpr[1];
    __atomic_clear(&command_read_lock, __ATOMIC_RELEASE);
}
void sample_command_reads(Object& o, void* a) {
    auto control = at<void*>(a, 0x48);
    if (!command_read_installed || o.id >> 16 >= 128 || !control ||
        at<unsigned long>(at<void*>(control, 0), 0x378) != image_base + 0x55ea70)
        return;
    while (__atomic_test_and_set(&command_read_lock, __ATOMIC_ACQUIRE)) {
    }
    const auto& record = command_read_records[o.id >> 16];
    if (record.accessor == a && record.id == o.id)
        o.command_reads = record.history;
    o.command_reads.valid = 1;
    __atomic_clear(&command_read_lock, __ATOMIC_RELEASE);
}
void install_command_reads(unsigned long base) {
    if (at<unsigned>((void*)base, 0x55eaa4) == 0xf9408a88 &&
        at<unsigned>((void*)base, 0x55eaa8) == 0xb9407d1c &&
        at<unsigned>((void*)base, 0x55eaac) == 0x29516513 &&
        at<unsigned>((void*)base, 0x55eabc) == 0xf9400688) {
        A64InlineHook((void*)(base + 0x55eabc), reinterpret_cast<void*>(fighter_command_read));
        command_read_installed = true;
    }
}
