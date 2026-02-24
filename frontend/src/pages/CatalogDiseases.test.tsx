import { describe, expect, it, vi, beforeEach } from 'vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { CatalogDiseases } from './CatalogDiseases'
import * as client from '../api/client'

const mockQueryClient = () => new QueryClient({
  defaultOptions: { queries: { retry: false } }
})

describe('CatalogDiseases', () => {
  const mockGetDiseases = vi.spyOn(client.api, 'getDiseases')
  const mockCreateDisease = vi.spyOn(client.api, 'createDisease')

  beforeEach(() => {
    mockGetDiseases.mockResolvedValue([])
    mockCreateDisease.mockResolvedValue({
      id: 1,
      name: 'Hypertension',
      icd10_code: 'I10',
      created_at: new Date().toISOString()
    })
  })

  it('opens modal and creates disease', async () => {
    const qc = mockQueryClient()
    render(
      <QueryClientProvider client={qc}>
        <CatalogDiseases />
      </QueryClientProvider>
    )

    // initial fetch
    expect(mockGetDiseases).toHaveBeenCalled()

    // open modal
    fireEvent.click(screen.getByRole('button', { name: /add disease/i }))

    // fill form
    fireEvent.change(screen.getByPlaceholderText(/disease name/i), { target: { value: 'Hypertension' } })
    fireEvent.change(screen.getByPlaceholderText(/icd-10 code/i), { target: { value: 'I10' } })

    fireEvent.click(screen.getByRole('button', { name: /save disease/i }))

    await waitFor(() => {
      expect(mockCreateDisease).toHaveBeenCalledWith('Hypertension', 'I10')
    })
  })
})
