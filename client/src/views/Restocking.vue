<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error" role="alert">{{ error }}</div>
    <div v-else>
      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.stats.budget') }}</div>
          <div class="stat-value">{{ money(budget) }}</div>
        </div>
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.stats.orderTotal') }}</div>
          <div class="stat-value">{{ money(orderTotal) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.stats.remaining') }}</div>
          <div class="stat-value">{{ money(remainingBudget) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.stats.itemsCovered') }}</div>
          <div class="stat-value">
            {{ t('restocking.itemsCoveredValue', { covered: recommendation.length, total: candidates.length }) }}
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.budget') }}</h3>
        </div>
        <div class="slider-block">
          <div class="slider-row">
            <label for="restocking-budget" class="slider-label">{{ t('restocking.budgetSlider') }}</label>
            <output for="restocking-budget" class="slider-value">{{ money(budget) }}</output>
          </div>
          <input
            id="restocking-budget"
            v-model.number="budget"
            type="range"
            class="budget-slider"
            min="0"
            :max="maxBudget"
            :step="BUDGET_STEP"
            :disabled="submitting || candidates.length === 0"
            :aria-valuetext="money(budget)"
          />
          <div class="slider-scale">
            <span>{{ money(0) }}</span>
            <span>{{ money(maxBudget) }}</span>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendation') }}</h3>
        </div>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.itemName') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th>{{ t('restocking.table.shortfall') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.lineTotal') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="recommendation.length === 0">
                <td colspan="7" class="empty-row">{{ candidates.length === 0 ? t('restocking.nothingToRestock') : t('restocking.empty') }}</td>
              </tr>
              <tr v-for="row in recommendation" :key="row.sku">
                <td><strong>{{ row.sku }}</strong></td>
                <td>{{ translateProductName(row.name) }}</td>
                <td>
                  <span :class="['badge', row.trend]">{{ t(`trends.${row.trend}`) }}</span>
                </td>
                <td>{{ row.shortfall }}</td>
                <td>
                  <strong>{{ row.quantity }}</strong>
                  <span v-if="row.partial" class="badge warning partial-badge" :title="t('restocking.partialHint')">
                    {{ t('restocking.partial') }}
                  </span>
                </td>
                <td>{{ money(row.unitCost) }}</td>
                <td><strong>{{ money(row.lineTotal) }}</strong></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="actions">
        <button
          type="button"
          class="place-order"
          :disabled="recommendation.length === 0 || submitting || !!confirmation"
          :aria-busy="submitting"
          @click="placeOrder"
        >
          {{ submitting ? t('restocking.submitting') : t('restocking.placeOrder') }}
        </button>
      </div>

      <div v-if="submitError" class="error" role="alert">{{ submitError }}</div>

      <div v-if="confirmation" class="card confirmation" role="status">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.successTitle') }}</h3>
        </div>
        <dl class="confirmation-list">
          <div>
            <dt>{{ t('restocking.orderNumber') }}</dt>
            <dd><strong>{{ confirmation.order_number }}</strong></dd>
          </div>
          <div>
            <dt>{{ t('restocking.total') }}</dt>
            <dd>{{ money(confirmation.total_cost) }}</dd>
          </div>
          <div>
            <dt>{{ t('restocking.leadTime') }}</dt>
            <dd>{{ t('restocking.leadTimeDays', { count: confirmation.lead_time_days }) }}</dd>
          </div>
          <div>
            <dt>{{ t('restocking.expectedDelivery') }}</dt>
            <dd>{{ formatDate(confirmation.expected_delivery) }}</dd>
          </div>
        </dl>
        <router-link to="/orders" class="view-link">{{ t('restocking.viewOrder') }}</router-link>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

const BUDGET_STEP = 500

// Money is computed in integer cents so repeated additions never drift.
const toCents = (usd) => Math.round(usd * 100)

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, currentLocale, translateProductName } = useI18n()

    const loading = ref(true)
    const error = ref(null)
    const forecasts = ref([])
    const budget = ref(0)
    const submitting = ref(false)
    const submitError = ref(null)
    const confirmation = ref(null)

    // Two decimals: unit costs like $18.25 would otherwise display rounded and not match line totals.
    const money = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)

    const formatDate = (dateString) => {
      const date = new Date(dateString)
      if (isNaN(date.getTime())) return '-'
      return date.toLocaleDateString(currentLocale.value === 'ja' ? 'ja-JP' : 'en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
      })
    }

    // Items that need restocking and can be priced; everything else is ignored.
    const candidates = computed(() => {
      return forecasts.value
        .map(f => ({
          sku: f.item_sku,
          name: f.item_name,
          trend: f.trend,
          shortfall: f.forecasted_demand - f.current_demand,
          unitCost: f.unit_cost
        }))
        .filter(c =>
          Number.isFinite(c.shortfall) && c.shortfall > 0 &&
          typeof c.unitCost === 'number' && Number.isFinite(c.unitCost) && c.unitCost > 0
        )
        // Increasing-trend first, then biggest shortfall; SKU keeps the order deterministic.
        .sort((a, b) => {
          const trendDiff = (b.trend === 'increasing') - (a.trend === 'increasing')
          if (trendDiff !== 0) return trendDiff
          if (b.shortfall !== a.shortfall) return b.shortfall - a.shortfall
          return a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0
        })
    })

    // Slider maximum: cost of covering every shortfall, rounded up to the next 1,000.
    const maxBudget = computed(() => {
      const totalCents = candidates.value.reduce((sum, c) => sum + c.shortfall * toCents(c.unitCost), 0)
      return Math.ceil(totalCents / 100 / 1000) * 1000
    })

    // Greedy walk: a skipped item (cannot afford even one unit) does not stop
    // the loop because a cheaper item further down may still fit.
    const recommendation = computed(() => {
      let remainingCents = toCents(Math.max(0, Number(budget.value) || 0))
      const rows = []
      for (const c of candidates.value) {
        const unitCents = toCents(c.unitCost)
        const quantity = Math.min(c.shortfall, Math.floor(remainingCents / unitCents))
        if (quantity <= 0) continue
        const lineCents = quantity * unitCents
        remainingCents -= lineCents
        rows.push({
          ...c,
          quantity,
          partial: quantity < c.shortfall,
          lineCents,
          lineTotal: lineCents / 100
        })
      }
      return rows
    })

    const orderTotal = computed(() => recommendation.value.reduce((sum, r) => sum + r.lineCents, 0) / 100)
    const remainingBudget = computed(() => (toCents(budget.value) - toCents(orderTotal.value)) / 100)

    // Any change to the budget invalidates a previous result or error message.
    // Clearing the confirmation also re-enables Place Order, which stays disabled
    // after a success so the same recommendation cannot be submitted twice.
    watch(budget, () => {
      submitError.value = null
      confirmation.value = null
    })

    const loadForecasts = async () => {
      try {
        loading.value = true
        error.value = null
        forecasts.value = await api.getDemandForecasts()
        // Default to half of the max, snapped to the slider step.
        budget.value = Math.round(maxBudget.value / 2 / BUDGET_STEP) * BUDGET_STEP
      } catch (err) {
        error.value = t('restocking.loadError') + ': ' + err.message
        console.error('Restocking load error:', err)
      } finally {
        loading.value = false
      }
    }

    const placeOrder = async () => {
      // Guard against double clicks / Enter repeats while a request is in flight.
      if (submitting.value || recommendation.value.length === 0) return
      submitting.value = true
      submitError.value = null
      confirmation.value = null
      const payload = {
        budget: budget.value,
        items: recommendation.value.map(r => ({ sku: r.sku, quantity: r.quantity }))
      }
      try {
        const order = await api.createRestockingOrder(payload)
        confirmation.value = order
      } catch (err) {
        // Server `detail` is English with USD amounts, so show a translated message
        // chosen by status code and keep the raw detail for the console only.
        const status = err.response?.status
        if (status === 400) submitError.value = t('restocking.errorOverBudget')
        else if (status === 404) submitError.value = t('restocking.errorItemUnavailable')
        else submitError.value = t('restocking.errorGeneric')
        console.error('Restocking order error:', err.response?.data?.detail, err)
      } finally {
        submitting.value = false
      }
    }

    onMounted(loadForecasts)

    return {
      t,
      BUDGET_STEP,
      loading,
      error,
      budget,
      maxBudget,
      candidates,
      recommendation,
      orderTotal,
      remainingBudget,
      submitting,
      submitError,
      confirmation,
      money,
      formatDate,
      translateProductName,
      placeOrder
    }
  }
}
</script>

<style scoped>
.slider-block {
  padding: 0 1.5rem 1.5rem;
}

.slider-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.75rem;
}

.slider-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: #64748b;
}

.slider-value {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #3b82f6;
  cursor: pointer;
}

.budget-slider:focus-visible {
  outline: 2px solid #3b82f6;
  outline-offset: 4px;
  border-radius: 4px;
}

.slider-scale {
  display: flex;
  justify-content: space-between;
  margin-top: 0.5rem;
  font-size: 0.813rem;
  color: #64748b;
}

.empty-row {
  text-align: center;
  color: #64748b;
  padding: 2rem 1rem;
}

.partial-badge {
  margin-left: 0.5rem;
}

.actions {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 1.5rem;
}

.place-order {
  padding: 0.625rem 1.5rem;
  /* #2563eb: white text on #3b82f6 is only ~3.7:1, below the 4.5:1 AA minimum */
  background: #2563eb;
  color: white;
  border: none;
  border-radius: 6px;
  font-size: 0.938rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}

.place-order:hover:not(:disabled) {
  background: #1d4ed8;
  transform: translateY(-1px);
  box-shadow: 0 2px 4px rgba(59, 130, 246, 0.3);
}

.place-order:focus-visible {
  outline: 2px solid #0f172a;
  outline-offset: 2px;
}

.place-order:disabled {
  background: #e2e8f0;
  color: #64748b;
  cursor: not-allowed;
}

.confirmation-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 1rem;
  margin: 0;
  padding: 0 1.5rem 1rem;
}

.confirmation-list dt {
  font-size: 0.813rem;
  color: #64748b;
  margin-bottom: 0.25rem;
}

.confirmation-list dd {
  margin: 0;
  color: #0f172a;
  font-size: 1rem;
}

.view-link {
  display: inline-block;
  margin: 0 1.5rem 1.5rem;
  color: #2563eb;
  font-weight: 500;
}

.view-link:hover {
  color: #1d4ed8;
}
</style>
