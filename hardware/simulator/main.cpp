#include "Vsoc.h"
#include "Vsoc___024root.h"
#include "verilated.h"

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

namespace {

using u8 = std::uint8_t;
using u32 = std::uint32_t;

constexpr u32 kMemoryWords = 16384;
constexpr u32 kPeripheralPage = 0x1000;
constexpr u32 kExitRegister = 0x10003004;
constexpr u32 kResetCycles = 6;
constexpr u32 kDrainCycles = 8000;
constexpr u32 kSettleCycles = 4;
constexpr u32 kFlashReadCommand = 0x03;
constexpr u32 kFlashCommandBits = 32;
constexpr u32 kLoggedFlashBits = 40;
constexpr std::size_t kLoggedAccesses = 6000;
constexpr std::size_t kLoggedClockEdges = 40;

struct Access { u32 cycle, address, value, repeats, last_cycle; char kind; };
struct Write { u32 cycle, address, data, byte_enable; };
struct Edge { u32 cycle; int level; };
struct Region { u32 address, length; };

u32 next_pattern_state(u32 state) { return state * 1103515245u + 12345u; }

u8 flash_byte(u32 address, u32 seed) {
  u32 x = (address * 2654435761u) ^ (seed * 40503u + 77u);
  x ^= x >> 13;
  x *= 1274126177u;
  return static_cast<u8>(x >> 21);
}

class Memory {
 public:
  explicit Memory(Vsoc& soc) : words_(soc.rootp->soc__DOT__mem) {
    for (u32 i = 0; i < kMemoryWords; i++) words_[i] = 0;
  }
  void write_word(u32 address, u32 value) { words_[index(address)] = value; }
  void write(u32 address, u8 value) {
    const u32 shift = 8 * (address & 3);
    u32& word = words_[index(address)];
    word = (word & ~(0xffu << shift)) | (u32(value) << shift);
  }
  u8 read(u32 address) const { return static_cast<u8>(words_[index(address)] >> (8 * (address & 3))); }

 private:
  static u32 index(u32 address) { return (address & 0xffff) >> 2; }
  decltype(Vsoc___024root::soc__DOT__mem)& words_;
};

bool load_firmware(const char* path, Memory& memory) {
  std::FILE* file = std::fopen(path, "rb");
  if (!file) return false;
  u8 byte;
  u32 address = 0;
  while (address < kMemoryWords * 4 && std::fread(&byte, 1, 1, file) == 1) memory.write(address++, byte);
  std::fclose(file);
  return true;
}

void fill_pattern(Memory& memory, u32 address, u32 length, u32 seed, u32 always_set) {
  u32 state = seed;
  for (u32 k = 0; k < length; k++) {
    state = next_pattern_state(state);
    memory.write(address + k, static_cast<u8>((state >> 16) | always_set));
  }
}

bool prepare(const char* instruction, Memory& memory, u32 flash_seed, std::vector<Region>& dumps) {
  u32 x, y, z;
  if (std::sscanf(instruction, "pat:%x:%u:%u", &x, &y, &z) == 3) {
    fill_pattern(memory, x, y, z, 0);
  } else if (std::sscanf(instruction, "nz:%x:%u:%u", &x, &y, &z) == 3) {
    fill_pattern(memory, x, y, z, 1);
  } else if (std::sscanf(instruction, "flash:%x:%u:%x", &x, &y, &z) == 3) {
    for (u32 k = 0; k < y; k++) memory.write(x + k, flash_byte(z + k, flash_seed));
  } else if (std::sscanf(instruction, "fill:%x:%u:%x", &x, &y, &z) == 3) {
    for (u32 k = 0; k < y; k++) memory.write(x + k, static_cast<u8>(z));
  } else if (std::sscanf(instruction, "flip:%x", &x) == 1) {
    memory.write(x, static_cast<u8>(~memory.read(x)));
  } else if (std::sscanf(instruction, "dump:%x:%u", &x, &y) == 2) {
    dumps.push_back({x, y});
  } else if (std::sscanf(instruction, "%x=%x", &x, &y) == 2) {
    memory.write_word(x, y);
  } else {
    return false;
  }
  return true;
}

class FlashChip {
 public:
  explicit FlashChip(u32 seed) : seed_(seed) {}

  void step(Vsoc& soc, u32 cycle) {
    if (soc.spi_cs_no != deselected_) change_selection(soc.spi_cs_no);
    if (!deselected_ && soc.spi_sck_o != clock_) {
      edges.push_back({cycle, soc.spi_sck_o});
      if (soc.spi_sck_o) receive_bit(soc.spi_mosi_o);
      else if (bits_ >= kFlashCommandBits) soc.spi_miso_i = next_output_bit();
    }
    clock_ = soc.spi_sck_o;
    if (deselected_) soc.spi_miso_i = 1;
  }

  std::vector<std::vector<u32>> commands;
  std::vector<Edge> edges;

 private:
  void change_selection(int deselected) {
    deselected_ = deselected;
    bits_ = shift_ = address_ = 0;
    output_ = 0xff;
    if (!deselected) commands.emplace_back();
  }
  void receive_bit(int bit) {
    shift_ = (shift_ << 1) | u32(bit);
    bits_++;
    if (bits_ % 8) return;
    if (bits_ <= kLoggedFlashBits) commands.back().push_back(shift_ & 0xff);
    if (bits_ == kFlashCommandBits) {
      address_ = shift_ & 0xffffff;
      reading_ = (shift_ >> 24) == kFlashReadCommand;
    }
  }
  int next_output_bit() {
    const u32 bit = bits_ - kFlashCommandBits;
    if (bit % 8 == 0) output_ = reading_ ? flash_byte(address_ + bit / 8, seed_) : 0xff;
    return (output_ >> (7 - bit % 8)) & 1;
  }

  u32 seed_, shift_ = 0, bits_ = 0, address_ = 0, output_ = 0xff;
  int deselected_ = 1, clock_ = 0;
  bool reading_ = false;
};

struct Recording {
  int exit_code = -1;
  u32 cycles = 0, frames = 0, pushes = 0, jobs = 0, finished_jobs = 0, samples = 0, transfers = 0;
  std::vector<Access> accesses;
  std::vector<Write> dma_writes;
  std::vector<Edge> serial_edges;

  void record_access(const Vsoc& soc, u32 cycle) {
    if (!soc.d_req_o || (soc.d_addr_o >> 16) != kPeripheralPage) return;
    const char kind = soc.d_we_o ? 'W' : 'R';
    const u32 value = soc.d_we_o ? soc.d_wdata_o : soc.d_rdata_o;
    const bool repeated = !accesses.empty() && kind == 'R' && accesses.back().kind == 'R' &&
                          accesses.back().address == soc.d_addr_o && accesses.back().value == value;
    if (repeated) {
      accesses.back().repeats++;
      accesses.back().last_cycle = cycle;
    } else {
      accesses.push_back({cycle, soc.d_addr_o, value, 1, cycle, kind});
    }
    if (kind == 'W' && soc.d_addr_o == kExitRegister) exit_code = static_cast<int>(value);
  }

  void count_events(const Vsoc& soc, u32 cycle) {
    if (soc.dma_we_o) dma_writes.push_back({cycle, soc.dma_addr_o, soc.dma_wdata_o, soc.dma_be_o});
    frames += soc.uart_frame_o;
    pushes += soc.uart_push_o;
    jobs += soc.dma_start_o;
    finished_jobs += soc.dma_done_o;
    samples += soc.spi_sample_o;
    transfers += soc.spi_xfer_o;
  }
};

void clock_edge(Vsoc& soc, int level) {
  soc.clk_i = level;
  soc.eval();
}

void reset(Vsoc& soc) {
  soc.rst_ni = 1;
  soc.spi_miso_i = 1;
  clock_edge(soc, 0);
  soc.rst_ni = 0;
  soc.eval();
  for (u32 i = 0; i < kResetCycles; i++) {
    clock_edge(soc, 0);
    clock_edge(soc, 1);
  }
  soc.rst_ni = 1;
}

void run(Vsoc& soc, FlashChip& flash, Recording& recording, u32 max_cycles) {
  u32 drained = 0, exit_cycle = 0, cycle = 0;
  int serial_level = 1;
  for (; cycle < max_cycles + (drained ? kDrainCycles : 0); cycle++) {
    clock_edge(soc, 0);
    recording.record_access(soc, cycle);
    recording.count_events(soc, cycle);
    if (recording.exit_code >= 0 && drained == 0) {
      drained = 1;
      exit_cycle = cycle;
    }
    clock_edge(soc, 1);
    if (soc.uart_tx_o != serial_level) {
      serial_level = soc.uart_tx_o;
      recording.serial_edges.push_back({cycle, serial_level});
    }
    flash.step(soc, cycle);
    if (drained && ++drained > kSettleCycles && recording.finished_jobs >= recording.jobs) break;
  }
  recording.cycles = exit_cycle ? exit_cycle : cycle;
}

template <typename Items, typename Print>
void print_list(const char* name, const Items& items, std::size_t limit, Print print) {
  std::printf(",\"%s\":[", name);
  for (std::size_t i = 0; i < items.size() && i < limit; i++) {
    if (i) std::printf(",");
    print(items[i]);
  }
  std::printf("]");
}

void print_recording(const Recording& r, const FlashChip& flash, const Memory& memory, const std::vector<Region>& dumps) {
  std::printf("{\"exit_code\":%d,\"cycles\":%u,\"frames\":%u,\"pushes\":%u,\"jobs\":%u,\"samples\":%u,\"transfers\":%u",
              r.exit_code, r.cycles, r.frames, r.pushes, r.jobs, r.samples, r.transfers);
  const auto print_edge = [](const Edge& e) { std::printf("[%u,%d]", e.cycle, e.level); };
  print_list("accesses", r.accesses, kLoggedAccesses, [](const Access& a) {
    std::printf("[%u,\"%c\",%u,%u,%u,%u]", a.cycle, a.kind, a.address & 0xffff, a.value, a.repeats, a.last_cycle);
  });
  print_list("dma_writes", r.dma_writes, r.dma_writes.size(), [](const Write& w) {
    std::printf("[%u,%u,%u,%u]", w.cycle, w.address & 0xffff, w.data, w.byte_enable);
  });
  print_list("serial_edges", r.serial_edges, r.serial_edges.size(), print_edge);
  print_list("clock_edges", flash.edges, kLoggedClockEdges, print_edge);
  print_list("flash_commands", flash.commands, flash.commands.size(), [](const std::vector<u32>& bytes) {
    std::printf("[");
    for (std::size_t i = 0; i < bytes.size(); i++) std::printf("%s%u", i ? "," : "", bytes[i]);
    std::printf("]");
  });
  print_list("memory", dumps, dumps.size(), [&](const Region& region) {
    std::printf("[");
    for (u32 k = 0; k < region.length; k++) std::printf("%s%u", k ? "," : "", memory.read(region.address + k));
    std::printf("]");
  });
  std::printf("}\n");
}

}

int main(int argc, char** argv) {
  if (argc < 5) {
    std::fprintf(stderr, "usage: whosim firmware.bin fault_switch max_cycles flash_seed [preparation ...]\n");
    return 2;
  }
  VerilatedContext context;
  Vsoc soc{&context};
  Memory memory(soc);
  if (!load_firmware(argv[1], memory)) {
    std::fprintf(stderr, "cannot read the firmware image\n");
    return 3;
  }
#ifdef WHODUNIT_FAULT_SWITCH
  soc.fault_i = static_cast<u8>(std::strtoul(argv[2], nullptr, 10));
#endif
  const u32 max_cycles = std::strtoul(argv[3], nullptr, 10);
  const u32 flash_seed = std::strtoul(argv[4], nullptr, 10);
  std::vector<Region> dumps;
  for (int i = 5; i < argc; i++) {
    if (!prepare(argv[i], memory, flash_seed, dumps)) {
      std::fprintf(stderr, "unknown preparation: %s\n", argv[i]);
      return 4;
    }
  }
  FlashChip flash(flash_seed);
  Recording recording;
  reset(soc);
  run(soc, flash, recording, max_cycles);
  print_recording(recording, flash, memory, dumps);
  return 0;
}
